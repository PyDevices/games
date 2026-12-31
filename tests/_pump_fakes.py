# SPDX-FileCopyrightText: 2026 Brad Barnett
#
# SPDX-License-Identifier: MIT

"""Stand in for native audio modules used in Gamekit tests."""

RATE = 48000
CHANNELS = 2
STATUS_WORDS = 32
STATUS_BYTES = STATUS_WORDS * 8


class FakeSample:
    """An audiosample-shaped source: a fixed number of identical blocks."""

    bits_per_sample = 16
    samples_signed = True

    def __init__(self, blocks=8, block=1024, channel_count=CHANNELS,
                 sample_rate=RATE, name=None):
        self.sample_rate = sample_rate
        self.channel_count = channel_count
        self.max_buffer_length = block
        self._blocks = [bytes([(index + 1) % 251]) * block
                        for index in range(blocks)]
        self._at = 0
        if name is not None:
            self.__class__ = type(name, (FakeSample,), {})

    def reset(self):
        self._at = 0

    def next_block(self):
        if self._at >= len(self._blocks):
            return None
        block = self._blocks[self._at]
        self._at += 1
        return block


class FakeAudiocore:
    GET_BUFFER_DONE = 0
    GET_BUFFER_MORE_DATA = 1

    def get_structure(self, sample):
        return (0, sample.samples_signed, sample.max_buffer_length, 1)

    def get_buffer(self, sample):
        block = sample.next_block()
        if block is None:
            return (self.GET_BUFFER_DONE, b"")
        more = sample._at < len(sample._blocks)
        return (self.GET_BUFFER_MORE_DATA if more
                else self.GET_BUFFER_DONE, block)

    def reset_buffer(self, sample):
        sample.reset()


class FakeRing:
    def __init__(self, **kwargs):
        self.kwargs = kwargs
        self.data = bytearray()
        self.sample_rate = kwargs.get("sample_rate", RATE)
        self.channel_count = kwargs.get("channel_count", CHANNELS)
        self.bits_per_sample = 16
        self.max_buffer_length = (kwargs.get("frames", 256)
                                  * self.channel_count * 2)
        # A ring with room for `capacity` blocks and not a byte more. It was
        # 1 MB, which is not a ring at all: a whole file fitted in one pass,
        # so a producer that was never topped up again looked exactly like
        # one that was, and the plant for "nothing reads the file on this
        # path" came back green.
        self.room = int(kwargs.get("capacity", 6)) * self.max_buffer_length

    def write(self, view):
        took = min(len(view), self.room - len(self.data))
        self.data.extend(bytes(view[:took]))
        return took

    def level(self):
        return len(self.data)

    def next_block(self):
        """What the pump pulls out of it: whole blocks only, as the C ring
        does -- anything shorter stays put."""
        block = self.max_buffer_length
        if len(self.data) < block:
            return None
        out = bytes(self.data[:block])
        del self.data[:block]
        return out

    def deinit(self):
        pass


class FakeDecode:
    """The native sample API. A test advances the worker separately from feed()."""

    sample_rate = 44100
    bits_per_sample = 16
    channel_count = 2

    def __init__(self, file, *, codec="vorbis", loop=False, ahead=16384):
        self.file, self.codec, self.loop, self.ahead = file, codec, loop, ahead
        self.state = 1
        self.decoded = 0
        self.pcm = bytearray()
        self.input = bytearray(1)
        self.pending = file.readinto(self.input)
        self.rewind = False
        self.feeds = 0
        self.stops = 0

    def feed(self):
        self.feeds += 1
        if self.pending or self.state == 3:
            return 0
        if self.rewind:
            self.file.seek(0)
            self.rewind = False
        self.pending = self.file.readinto(self.input)
        if not self.pending:
            if self.loop:
                self.rewind = True
            else:
                self.state = 2
        return self.pending

    def step(self):
        if self.pending:
            self.pcm.extend(self.input * 1024)
            self.decoded += 1024
            self.pending = 0
        elif self.state == 2:
            self.state = 3

    def next_block(self):
        if self.pcm:
            block = bytes(self.pcm[:1024])
            del self.pcm[:1024]
            return block
        return None if self.state == 3 else bytes(1024)

    def stats(self):
        return (self.decoded, 0, 0, 0, self.state, len(self.pcm), self.pending, 0)

    def deinit(self):
        self.stops += 1


class FakeEngine:
    """``audiopump``: the names `audiodev.pump` requires, and a log."""

    STATUS_WORDS = STATUS_WORDS
    STATUS_BYTES = STATUS_BYTES

    def __init__(self, *, threads=True, spawn_error=None):
        # An instance attribute, so a test can `del engine.Ring` and stand
        # for a build that shipped the engine without one.
        self.Ring = FakeRing
        self.calls = []
        self.spawned = None
        self.alive = False
        self.parked = False
        self._threads = threads
        self._spawn_error = spawn_error
        self.frame = 0
        self.loop = False

    # the six names module() insists on
    def spawn(self, sample, blocks, status, ring=None, loop=False,
              timeout_ms=0):
        # `loop` is the engine's since the split: the pump IS the output, so
        # the flag sits on it the way CircuitPython puts it on `I2SOut.play`.
        # A fake that does not take it turns every caller into "the audio
        # pump would not take this graph" and the whole file goes red at once.
        if self._spawn_error is not None:
            raise RuntimeError(self._spawn_error)
        if self.alive:
            # The real engine's words, and the real engine's refusal: there is
            # one pump. A fake that quietly accepted a second spawn could not
            # show what a service tick landing inside a rearrangement does,
            # which is the whole of the P4's `Peripheral in use`.
            raise ValueError(
                "a pump is already spawned; call audiopump.shutdown() first")
        self.calls.append(("spawn", sample))
        self.spawned = sample
        self.loop = bool(loop)
        self.alive = True
        return True

    def shutdown(self):
        self.calls.append(("shutdown", None))
        self.alive = False

    def running(self):
        return self.alive

    def retarget(self, sample, loop=None):
        # `loop=None` means "leave it as spawn() set it", which is what every
        # caller that predates the keyword wanted. A fake that does not take
        # it turns the live branch into a TypeError, `audiodev` reports "the
        # audio pump would not take this graph", and the file goes red in a
        # way that names the fake rather than the code.
        self.calls.append(("retarget", sample))
        self.spawned = sample
        if loop is not None:
            self.loop = bool(loop)

    def drain(self, into):
        """Hand back one block of whatever the pump is pointed at.

        The real engine pulls the graph on its own thread and writes into a
        ring this copies out of. Here the pull happens inside the drain,
        which is the same bytes in the same order without a thread.
        """
        if self.spawned is None or not self.alive:
            return 0
        block = self.spawned.next_block()
        if block is None:
            self.alive = False       # the source ran out: the pump stops
            return 0
        count = min(len(block), len(into))
        into[:count] = block[:count]
        self.frame += count // (CHANNELS * 2)
        return count

    def park(self, timeout_us=0):
        self.parked = True
        return True

    # the optional ones
    def unpark(self):
        self.parked = False

    def threaded(self):
        return self._threads

    def driver(self):
        return "pthread" if self._threads else "none"

    def now(self):
        return self.frame

    def info(self, sample):
        return (sample.sample_rate, sample.channel_count, 16,
                getattr(sample, "max_buffer_length", 1024))

    def targets(self):
        """Every root the pump has been pointed at, in order."""
        return [sample for name, sample in self.calls
                if name in ("spawn", "retarget")]
