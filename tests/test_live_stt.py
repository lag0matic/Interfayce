import threading
import time
from unittest.mock import patch

from interfayce.live_stt import clean_transcript, caption_tail, LiveCaptionPublisher, RemoteLiveSession
from interfayce.comms import CommsDictation


def test_garbage_filter_preserves_short_speech():
    assert clean_transcript("<unk> <|nospeech|> ...") == ""
    assert clean_transcript("<unk> Oh, mm! <blank>") == "Oh, mm!"
    assert clean_transcript("I like <3") == "I like <3"


def test_rolling_caption_keeps_recent_whole_words():
    text = " ".join("word" + str(i) for i in range(50))
    tail = caption_tail(text)
    assert len(tail) <= 144
    assert tail.endswith("word49")
    assert tail.startswith("…word")


def test_partial_corrections_settle_and_final_flushes():
    sent = []
    now = [0.]
    publisher = LiveCaptionPublisher(sent.append, lambda: now[0])
    publisher.update("We like cats")
    assert sent == []
    publisher.update("We like cuddles")
    assert sent == ["We like"]
    publisher.update("We like cuddles today")
    assert sent == ["We like"]
    now[0] = 1.1
    publisher.update("We like cuddles today")
    assert sent[-1] == "We like cuddles today"
    publisher.update("We like cuddles today.", final=True)
    assert sent[-1] == "We like cuddles today."


def test_early_revision_does_not_collapse_visible_caption():
    sent, now = [], [0.0]
    publisher = LiveCaptionPublisher(sent.append, lambda: now[0])
    first = "Well I think we should go watch a movie"
    publisher.update(first)
    publisher.update(first)
    now[0] = 2.0
    revised = "Well I thought we should go watch a movie."
    publisher.update(revised)
    assert sent == [first]
    publisher.update(revised)
    assert sent[-1] == revised
    now[0] = 4.0
    publisher.update("Well I thought")
    publisher.update("Well I thought")
    assert sent[-1] == revised
    publisher.update("Well I thought.", final=True)
    assert sent[-1] == "Well I thought."


def test_revision_preserves_overflow_reading_deadline():
    sent, now = [], [0.0]
    publisher = LiveCaptionPublisher(sent.append, lambda: now[0])
    first = " ".join(f"word{i}" for i in range(35))
    publisher.update(first)
    publisher.update(first)
    deadline = publisher.rollover_at
    now[0] = 1.0
    revised = first.replace("word1 ", "word1, ")
    publisher.update(revised)
    assert len(sent) == 1
    assert publisher.rollover_at == deadline
    now[0] = 7.0
    publisher.update(revised)
    assert sent[-1] == caption_tail(revised)


class Osc:
    def __init__(self):
        self.messages = []
    def send_chatbox_message(self, text):
        self.messages.append(text)
    def set_typing(self, value):
        pass
    def clear_chatbox(self):
        self.messages.append("<clear>")


def test_overflow_waits_seven_seconds_even_on_release():
    sent, now = [], [0.0]
    publisher = LiveCaptionPublisher(sent.append, lambda: now[0])
    opening = " ".join(f"word{i}" for i in range(20))
    publisher.update(opening, final=True)
    long = opening + " and some more words that overflow the caption"
    now[0] = 1.0
    assert publisher.update(long, final=True) == opening
    assert publisher.pending_rollover
    now[0] = 7.9
    publisher.update(long, final=True)
    assert sent == [opening]
    now[0] = 8.0
    publisher.update(long, final=True)
    assert sent[-1] == caption_tail(long)
    assert not publisher.pending_rollover
    now[0] = 9.0
    publisher.update(long + " more", final=True)
    assert len(sent) == 2
    now[0] = 15.0
    publisher.update(long + " more", final=True)
    assert sent[-1].endswith(" more")


def test_first_large_result_shows_opening_before_tail():
    sent, now = [], [0.0]
    publisher = LiveCaptionPublisher(sent.append, lambda: now[0])
    text = " ".join(f"word{i}" for i in range(50))
    publisher.update(text, final=True)
    assert sent[0].startswith("word0 ")
    assert len(sent[0]) <= 144
    assert publisher.pending_rollover
    now[0] = 7.0
    publisher.update(text, final=True)
    assert sent[-1] == caption_tail(text)
    assert not publisher.pending_rollover


def test_configured_rollover_limits_control_deadline():
    for delay in (3, 5, 15):
        sent, now = [], [0.0]
        publisher = LiveCaptionPublisher(sent.append, lambda: now[0], rollover_seconds=delay)
        text = " ".join(f"word{i}" for i in range(50))
        publisher.update(text, final=True)
        now[0] = delay - 0.1
        publisher.update(text, final=True)
        assert len(sent) == 1
        now[0] = delay
        publisher.update(text, final=True)
        assert sent[-1] == caption_tail(text)
        assert not publisher.pending_rollover


def test_release_waits_for_rollover_and_clear_can_cancel_it():
    text = " ".join(f"word{i}" for i in range(50))
    class Stream:
        def push(self, *args):
            pass
        def finish(self):
            return text
        def close(self):
            pass
    class Transcriber:
        def start_stream(self, callback):
            return Stream()
    for clear in (False, True):
        first = threading.Event()
        class SignallingOsc(Osc):
            def send_chatbox_message(self, message):
                super().send_chatbox_message(message)
                first.set()
        osc = SignallingOsc()
        comms = CommsDictation(Transcriber(), threading.Lock(),
                              capture=lambda *a, **k: object(), osc=osc)
        comms.start()
        assert first.wait(1)
        assert osc.messages[0].startswith("word0 ")
        comms._thread.join(1)
        assert not comms._thread.is_alive()
        assert not comms._command_lock.locked()
        timer = comms._rollover_timer
        assert timer is not None
        if clear:
            comms.clear()
        timer.join(8)
        assert not comms._thread.is_alive()
        if clear:
            assert osc.messages[-1] == "<clear>"
            assert comms.snapshot().state == "CLEARED"
        else:
            assert osc.messages[-1] == caption_tail(text)
            assert comms.snapshot().state == "SENT"


def test_stream_shows_text_before_release_and_clear_suppresses_late_results():
    active = threading.Event()
    class Stream:
        def push(self, *args):
            pass
        def finish(self):
            return "hello world finished"
        def close(self):
            pass
    class Transcriber:
        def start_stream(self, callback):
            self.callback = callback
            return Stream()
        def transcribe(self, audio):
            raise AssertionError("Streaming succeeded")
    transcriber = Transcriber()
    def capture(stop, **kwargs):
        assert "on_chunk" in kwargs
        transcriber.callback("hello world")
        transcriber.callback("hello world again")
        active.set()
        stop.wait(2)
        return object()
    osc = Osc()
    comms = CommsDictation(transcriber, threading.Lock(), capture=capture, osc=osc)
    comms.start()
    assert active.wait(1)
    assert osc.messages == ["hello world"]
    comms.clear()
    comms.stop()
    comms._thread.join(1)
    assert osc.messages == ["hello world", "<clear>"]
    assert comms.snapshot().state == "CLEARED"


def test_failed_stream_reuses_complete_recording():
    audio = object()
    class Stream:
        def push(self, *args):
            pass
        def finish(self):
            raise OSError("server disconnected")
        def close(self):
            pass
    class Transcriber:
        def start_stream(self, callback):
            return Stream()
        def transcribe(self, recording):
            assert recording is audio
            return "<unk> still here"
    osc = Osc()
    comms = CommsDictation(Transcriber(), threading.Lock(),
        capture=lambda *a, **k: audio, osc=osc)
    comms.start()
    comms._thread.join(1)
    assert osc.messages == ["still here"]


def test_worker_resamples_in_order_and_sends_final_tail():
    requests = []
    def request(self, method, url, body=None):
        requests.append((method, url, body))
        if url == self.base:
            return {"session": "test"}
        return {"text": "hello"}
    with patch.object(RemoteLiveSession, "_request", request):
        session = RemoteLiveSession("http://localhost/v1/audio/transcriptions", {}, lambda t: None)
        for i in range(10):
            session.push(bytes(4410 * 2), 44100, 2)
        assert session.finish() == "hello"
    chunks = [r for r in requests if "?sequence" in r[1]]
    assert chunks[-1][1].endswith("final=1")
    assert abs(sum(len(r[2]) for r in chunks) - 32000) <= 2
    assert "sequence=0" in chunks[0][1]


def test_close_unblocks_finish_while_network_request_is_stalled():
    entered, release, finished = threading.Event(), threading.Event(), threading.Event()
    errors = []
    def request(self, method, url, body=None):
        if method == 'POST':
            entered.set()
            release.wait(2)
            return {'session': 'fake'}
        return {}
    with patch.object(RemoteLiveSession, '_request', request):
        session = RemoteLiveSession('http://localhost/v1/audio/transcriptions', {}, lambda t: None)
        assert entered.wait(1)
        def finish():
            try:
                session.finish()
            except RuntimeError as error:
                errors.append(str(error))
            finally:
                finished.set()
        worker = threading.Thread(target=finish)
        worker.start()
        try:
            session.close()
            assert finished.wait(.5), 'Cancellation waited for the stalled network request'
            assert errors == ['Streaming transcription cancelled']
        finally:
            release.set()
            worker.join(2)
            session.worker.join(2)
