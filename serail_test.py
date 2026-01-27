import serial

ser = serial.Serial('/dev/ttyS0', 115200, timeout=1)
print(ser.readline())
