class PodcastError(Exception):
    """An error whose message is meant for the user; the CLI prints it without a traceback."""
