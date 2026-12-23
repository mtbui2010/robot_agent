




class Transport(ABC):
    """open/close, send already-clipped targets, read state, tell time."""

    @abstractmethod
    def open(self) -> None:
        """Open the link."""

    @abstractmethod
    def close(self) -> None:
        """Close the link (idempotent)."""

    @abstractmethod
    def send(self, targets: Mapping) -> None:
        """Send targets that the safety layer has already clipped."""

    @abstractmethod
    def read_state(self) -> Optional[tuple]:
        """(positions dict, stamp in seconds) or None when no state arrived."""

    @abstractmethod
    def now(self) -> float:
        """Monotonic seconds (injected so tests control time)."""


class FakeTransport(Transport):
    """In-memory transport for tests: records sends, serves a settable state and clock."""

    def __init__(self, state=None, clock=0.0):  # state: {joint: position}; clock: seconds
        self.state = dict(state or {})  # what read_state reports
        self.clock = clock  # fake monotonic time
        self.sent = []  # every dict passed to send, in order
        self.opened = False  # True between open and close
        self._drop = False  # True makes read_state return None

    def open(self):
        self.opened = True  # no real link is touched

    def close(self):
        self.opened = False  # the fake link is just a flag

    def send(self, targets):
        self.sent.append(dict(targets))  # keep a copy so later edits do not change history

    def read_state(self):
        if self._drop:
            return None  # simulate a silent robot
        return dict(self.state), self.clock  # the state is stamped with the fake clock

    def now(self):
        return self.clock  # time moves only when a test calls advance()

    def advance(self, dt):
        """Move the fake clock forward by dt seconds."""
        self.clock += dt

    def drop_state(self, dropped=True):
        """Stop (or resume) reporting state."""
