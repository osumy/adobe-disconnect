class IncorrectPasswordError(Exception):
    """Exception raised for incorrect password errors."""

    def __init__(self, message="The password is not correct."):
        self.message = message
        super().__init__(self.message)


class LoginFailedError(Exception):
    """Exception raised for login failed errors."""

    def __init__(self, message="Login failed."):
        self.message = message
        super().__init__(self.message)


class UsernameNotFoundError(Exception):
    """Exception raised for username not found errors."""

    def __init__(self, message="Username does not exist."):
        self.message = message
        super().__init__(self.message)


class LoginRequiredError(Exception):
    """Exception raised for login required errors."""

    def __init__(self, message="Please login first."):
        self.message = message
        super().__init__(self.message)


class VideoNotFoundError(Exception):
    """Exception raised for video not found errors."""

    def __init__(self, message="Video does not exist."):
        self.message = message
        super().__init__(self.message)


class ResolutionError(Exception):
    """Exception raised when the specified video resolution is unavailable."""

    def __init__(self, message="The requested video resolution is unavailable."):
        self.message = message
        super().__init__(self.message)
