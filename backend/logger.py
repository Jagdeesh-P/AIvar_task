import json
import logging
import time

class StructuredLogger:
    def __init__(self, log_file="agent.log"):
        self.logger = logging.getLogger("AgentLogger")
        self.logger.setLevel(logging.INFO)
        
        # Prevent adding multiple handlers in reload environments
        if not self.logger.handlers:
            fh = logging.FileHandler(log_file)
            formatter = logging.Formatter('%(message)s')
            fh.setFormatter(formatter)
            self.logger.addHandler(fh)

    def log_step(self, iteration_index: int, step_name: str, input_data: str, output_data: str, latency: float, error_status: str, token_usage: int):
        log_entry = {
            "timestamp": time.time(),
            "iteration_index": iteration_index,
            "step_name": step_name,
            "input": input_data,
            "output": output_data,
            "latency": round(latency, 3),
            "error_status": error_status,
            "token_usage": token_usage
        }
        self.logger.info(json.dumps(log_entry))

sys_logger = StructuredLogger()
