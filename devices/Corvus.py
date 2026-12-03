"""

    Helper object to interface with Corvus XYZ stage controller.



    The Corvus controller is operated by a LabView program runnning

    on the Laser TCT Setup NUC. This LabView program provides a

    webserver with which commands can be sent to the controller.



"""

import socket

import logging


from time import sleep


import numpy as np


# logging.basicConfig(level=logging.DEBUG)


class CorvusController:

    def __init__(self, hostname="10.0.0.1", port=6345):
        """Constructor



        Args:

            hostname (str, optional): Host where the LabView controller is running.

                                      Defaults to "10.0.0.1".

            port (int, optional): Port where the LabView controller is running.

                                  Defaults to 6345.

        """

        self.hostname = hostname

        self.port = port

        self.current_position = [0, 0, 0]

        self.is_moving = False

        self.movement_bounds = [[0, 150], [0, 70], [0, 70]]

        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

        self.sock.connect((self.hostname, self.port))

        # convert socket to file

        self.sock_file = self.sock.makefile("rw")

    def send_command(self, command):
        """Send a command to the LabView controller webserver

           and return the response.



        Args:

            command (str): Command to send



        Returns:

            str: Response of LabView webserver

        """

        # print(command)

        # if not (command == "PO?\r\n" or command[:3] == "MA="):

        #     raise ValueError("Invalid command")

        self.sock_file.write(command)

        self.sock_file.flush()

        response = self.sock_file.readline()

        logging.debug("Sent: " + command)

        logging.debug("Received: " + response)

        return response

    def get_status(self):
        """Get the current position and status of the stage.

        Updates the current_position and is_moving attributes.

        """

        response = self.send_command("PO?\r\n")

        response = response.split(",")

        positions, moving_int = response[:3], response[3]

        self.is_moving = bool(int(moving_int))

        self.current_position = [float(p) for p in positions]

    def move_to_coordinates(self, new_coordinates):
        """Move to a set of absolute coordinates



        Args:

            new_coordinates (list): New coordinates to move to in mm



        Raises:

            ValueError: Error if coordinates are outside of movement boundaries

        """

        if not self.check_coords_inside_boundaries(new_coordinates):

            raise ValueError("Coordinates outside of movement bounds")

        command = "MA={:0.5f},{:0.5f},{:0.5f}\r\n".format(*new_coordinates)

        # self.is_moving = True

        logging.debug(msg="Sending command: " + command)

        self.send_command(command)

        sleep(0.1)

        # Wait until XYZ stage has finished moving

        while self.is_moving:

            sleep(0.5)

            self.get_status()

    def check_coords_inside_boundaries(self, coords):
        """Check if some set of coordinates is inside the movement boundaries



        Args:

            coords (list): XYZ coordinates to check in mm



        Returns:

            Bool: True if the XYZ coordinates are valid, False otherwise

        """

        assert np.shape(coords) == (3,)

        for i in range(3):

            if (
                coords[i] < self.movement_bounds[i][0]
                or coords[i] > self.movement_bounds[i][1]
            ):

                return False

        return True

    def move_to_PM100(self):
        """Move to the position of the PM100 power meter"""

        # self.move_to_coordinates([140.9, 4.7, 57.048])

        self.move_to_coordinates([140.3, 10.3, 56.03])

        self.move_to_coordinates([140.3, 25.95, 56.03])
