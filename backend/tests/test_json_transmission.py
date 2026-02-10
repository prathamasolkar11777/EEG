
import unittest
import json
import time
import threading
import socket
import sys
import os

# Add root dir to path to allow running as script if needed
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..'))

from backend.transmitter import EEGTransmitter
from backend.receiver import StreamBuffer, EEGReceiver
from backend.common import config

class TestJSONTransmission(unittest.TestCase):
    
    def test_json_packet_structure(self):
        """Verify the JSON packet structure complies with the spec."""
        tx = EEGTransmitter(num_channels=8, sampling_rate=250, transmission_mode='wifi')
        sample = [1.0] * 8
        
        # Force JSON packet creation
        packet_bytes = tx._create_json_packet(sample)
        packet_str = packet_bytes.decode('utf-8').strip()
        
        packet = json.loads(packet_str)
        
        self.assertEqual(packet['type'], 'eeg')
        self.assertEqual(packet['version'], 1)
        self.assertIn('sequence', packet)
        self.assertIn('timestamp', packet)
        self.assertEqual(packet['channels'], 8)
        self.assertEqual(len(packet['samples']), 8)
        
    def test_stream_buffer_mixed_formats(self):
        """Test StreamBuffer handling mixed Binary and JSON frames."""
        buffer = StreamBuffer()
        
        # Create a mock binary frame (ending in 0x00)
        bin_frame = b'\x01\x02\x03\x00'
        
        # Create a mock JSON frame (ending in \n)
        json_frame = b'{"t":"test"}\n'
        
        # Add mixed data
        buffer.add(bin_frame + json_frame + bin_frame)
        
        frames = buffer.extract_frames()
        
        self.assertEqual(len(frames), 3)
        self.assertEqual(frames[0], ('binary', bin_frame))
        self.assertEqual(frames[1], ('json', json_frame))
        self.assertEqual(frames[2], ('binary', bin_frame))

    def test_receiver_parsing(self):
        """Test Receiver's ability to parse the JSON packet."""
        receiver = EEGReceiver(mode='wifi')
        
        # Valid JSON
        valid_json = json.dumps({
            'sequence': 1,
            'timestamp': 1000.0,
            'rate_code': 0xFA,
            'samples': [1, 2, 3]
        }).encode('utf-8')
        
        parsed = receiver._parse_json_frame(valid_json)
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed['sequence'], 1)
        
        # Invalid JSON
        invalid_json = b'{bad_json'
        parsed_bad = receiver._parse_json_frame(invalid_json)
        self.assertIsNone(parsed_bad)

if __name__ == '__main__':
    unittest.main()
