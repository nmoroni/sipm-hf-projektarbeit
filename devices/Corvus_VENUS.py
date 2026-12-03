"""
Utility class to communicate with Corvus motion controller via VENUS language


Commands: 
    pos (p) : get current position (non-blocking)
    status (st) : get current status 
    move (m)
    geterror (ge)
"""

import serial
from time import sleep

status_keys = [
    "Status current command execution",
    "Status Joystick or Handwheel",
    "Status Button A",
    "Machine error",
    "Status speed mode",
    "Status In-Window",
    "Status setinfunc",
    "Status motor enable, safety device",
    "Joystick button",
]


class CorvusController:
    def __init__(self, port="COM6", baudrate=115200):
        self.port = port
        self.baudrate = baudrate
        self.ser = serial.Serial(port, baudrate, timeout=0.1)
        self.ser.flushInput()
        self.ser.flushOutput()

    def get_current_position(self):
        """Return current position of stage in stage units

        Returns:
            list: array with XYZ position of stage in stage units
        """
        self.ser.write(b"p\r")
        response = self.ser.readline()
        response = response.decode("ascii").strip()

        return [float(x) for x in response.split()]

    def get_status(self):
        """Query current status of stage

        Returns:
            dict: Dictionary with status bits
        """
        self.ser.write(b"st\r")
        response = self.ser.readline().decode("ascii").strip()

        try:
            r = [float(x) for x in response.split()]
            dict_to_return = {}
            dict_to_return["Status current command execution"] = 0
            return dict_to_return
        except:
            pass

        # convert response from decimal float to binary
        response = bin(int(response))[2:].zfill(16)
        # create reponse directory from status keys
        response_dict = dict(zip(status_keys, [int(r) for r in response]))

        return response_dict

    def get_error_code(self):
        """Check if stage has encountered an error

        Returns:
            bool: True if stage has error, False otherwise
        """
        self.ser.write(b"ge\r")
        response = self.ser.readline().decode("ascii").strip()

        if response != "":
            try:
                r = [float(x) for x in response.split()]
                if len(r) == 3:
                    return False
            except:
                pass
            error_code = int(response)

            if error_code != 0:
                raise Exception(
                    "Stage has encountered an error. Error code: {}".format(error_code)
                )

            return error_code
        return response

    def move(self, x, y, z):
        """Move stage to absolute position

        Args:
            x (float): x position in stage units
            y (float): y position in stage units
            z (float): z position in stage units
        """
        # position resolution with 5 decimal places
        x, y, z = round(x, 5), round(y, 5), round(z, 5)
        command = "{:.5f} {:.5f} {:.5f} m\r".format(x, y, z)
        self.ser.write(command.encode("ascii"))
        # _ = self.ser.readline().decode("ascii").strip()

        # self.get_error_code()

        has_arrived = False
        while not has_arrived:
            has_arrived = self.get_current_position() == [x, y, z]
            # print("Moving to position: ", x, y, z)
            # print("Current position: ", self.get_current_position())
            # sleep(0.05)

    def start_move(self, x, y, z):
        """Move stage to absolute position

        Args:
            x (float): x position in stage units
            y (float): y position in stage units
            z (float): z position in stage units
        """
        # position resolution with 5 decimal places
        x, y, z = round(x, 5), round(y, 5), round(z, 5)
        command = "{:.5f} {:.5f} {:.5f} m\r".format(x, y, z)
        self.ser.write(command.encode("ascii"))
        # _ = self.ser.readline().decode("ascii").strip()

    def wait_until_move_done(self, x, y, z):
        x, y, z = round(x, 5), round(y, 5), round(z, 5)
        has_arrived = False
        count = 0
        while not has_arrived:
            has_arrived = self.get_current_position() == [x, y, z]
            count+=1
            # print("Current position: ", self.get_current_position())
            # sleep(0.05)

if __name__ == "__main__":

    controller = CorvusController()
    # print(controller.get_current_position())
    # print(controller.get_status())
    # print(controller.get_error_code())
    controller.move(64.13, 57.7, 51.7)
