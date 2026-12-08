class ServiceError(Exception):
    """Raised when a mock back-end service is unavailable or fails.

    The dialogue manager catches this and tells the user the action did NOT happen.
    """

    def __init__(self, service: str, message: str):
        super().__init__(f"{service}: {message}")
        self.service = service
        self.message = message
