import time

class CommandManager:
    """
    Handles command queuing and result retrieval.
    """
    def __init__(self):
        self.results = {}

    def prepare_command(self, target):
        self.results[target] = None

    def store_result(self, client, output, cwd):
        self.results[client] = {
            'output': output, 
            'cwd': cwd,
            'timestamp': time.time()
        }

    def get_result(self, target):
        if target in self.results and self.results[target] is not None:
            res = self.results[target]
            del self.results[target]
            return res
        return None