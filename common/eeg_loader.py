import csv
import time
import logging
from typing import Iterator, List, Tuple
from .config import get_logger

logger = get_logger(__name__)

class EEGFileLoader:
    """
    Loads and streams EEG data from a CSV file.
    
    Expected CSV Format (based on Session1/1.csv):
    Header: ,0,1,2... (Index, Ch1, Ch2...)
    Rows: Index, Val1, Val2...
    
    Values are presumed to be floats. 
    The transmitter expects integers (uV or raw ADC).
    We will scale the floats to integers.
    """
    
    def __init__(self, file_path: str, sampling_rate: int = 250, scale: float = 1e6):
        """
        Args:
            file_path: Path to CSV file.
            sampling_rate: Simulation rate in Hz.
            scale: Multiplier to convert float val to int (e.g. Volts -> uV).
        """
        self.file_path = file_path
        self.sampling_rate = sampling_rate
        self.scale = scale
        self.channels = 0
        self._generator = self._read_file()
        
    def _read_file(self) -> Iterator[List[int]]:
        """Yields one sample (list of ints) at a time."""
        with open(self.file_path, 'r', newline='') as f:
            reader = csv.reader(f)
            
            # Read Header
            header = next(reader, None)
            if not header:
                return
                
            # Detect channels (exclude index column if present)
            # Header: ['', '0', '1'...] -> col 0 is index
            start_col = 1 if header[0] == '' or header[0].lower() == 'index' else 0
            self.channels = len(header) - start_col
            logger.info(f"Opened {self.file_path}: Detected {self.channels} channels.")
            
            for row in reader:
                try:
                    # Parse floats and scale to int
                    # raw values from csv are typically floats
                    values = [int(float(x) * self.scale) for x in row[start_col:]]
                    yield values
                except ValueError:
                    continue
                    
    def stream(self, loop: bool = True) -> Iterator[List[int]]:
        """
        Yields samples at the defined sampling rate.
        """
        period = 1.0 / self.sampling_rate
        next_time = time.time()
        
        while True:
            for sample in self._read_file():
                yield sample
                
                # Rate limiting
                now = time.time()
                if next_time > now:
                    time.sleep(next_time - now)
                next_time += period
            
            if not loop:
                break
            
            # Reset generator for loop (not needed as we call _read_file again)
            logger.info("File Loop Restarting...")

    def get_num_channels(self) -> int:
        # We need to peek to know num_channels if stream hasn't started
        # But we parsed header in __init__ (actually in _read_file which is lazy)
        # Let's force-read header
        if self.channels == 0:
             with open(self.file_path, 'r', newline='') as f:
                reader = csv.reader(f)
                header = next(reader, None)
                if header:
                    start_col = 1 if header[0] == '' or header[0].lower() == 'index' else 0
                    self.channels = len(header) - start_col
        return self.channels
