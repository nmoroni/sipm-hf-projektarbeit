# Port 6340

# Command list:
# LS? - Get Laser Status
# LS=x - Set Laser Status
# IL? -Get Interlock Status
# TM? - Get Tune Mode
# TM=x - Set Tune Mode
# TV? - Get Tune value
# TV=x.x - Set Tune value
# LT? - Get Laser Temp.
# IF? - Get Int. Frequency


import socket
import logging


class PILAS:
    def __init__(self, hostname="10.0.0.1", port=6340):
        """Constructor

        Args:
            hostname (str, optional): Host where the LabView controller is running.
                                      Defaults to "10.0.0.1".
            port (int, optional): Port where the LabView controller is running.
                                  Defaults to 6340.
        """
        self.hostname = hostname
        self.port = port

        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.connect((self.hostname, self.port))

    def send_command(self, command):
        """Send a command to the LabView controller webserver
           and return the response.

           TODO : Actually parse response

        Args:
            command (str): Command to send

        Returns:
            str: Response of LabView webserver
        """

        self.sock.sendall(command.encode())

        logging.debug("Sent: " + command)

        return ""

    # def get_status(self):
    #     """Get the current position and status of the stage.
    #     Updates the current_position and is_moving attributes.
    #     """
    #     response = self.send_command("PO?\r\n")
    #     response = response.split(",")

    def set_tune(self, tune: float) -> None:
        """Set laser tune

        Args:
            tune (float) : New tune value in percent

        Raises:
            ValueError: Error if tune is not in [0,100]
        """
        if not 0 <= tune <= 100:
            raise ValueError("Tune in outside of movement bounds")

        command = "TV={:.1f}\r\n".format(tune)
        logging.debug(msg="Sending command: " + command)

        # print("Sending command: " + command)
        self.send_command(command)

    def set_internal_frequency(self, frequency: float) -> None:
        """Set laser frequency

        Args:
            frequency (float) : New frequency value in Hz
        """

        command = "IF={:.0f}\r\n".format(frequency)
        logging.debug(msg="Sending command: " + command)

        # print("Sending command: " + command)
        self.send_command(command)



    def set_laser_status(self, status: bool) -> None:
        """Set laser tune

        Args:
            tune (float) : New tune value in percent

        Raises:
            ValueError: Error if tune is not in [0,100]
        """

        command = "LS=" + str(int(status)) + "\r\n"
        logging.debug(msg="Sending command: " + command)

        # print("Sending command: " + command)
        self.send_command(command)
