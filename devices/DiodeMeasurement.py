""" Python class for reading the status of the diode measurement control

"""

import json
import socket
import numpy as np
from time import sleep


# constant for JSON request that obtains current state
# of Diode Measurement software
REQUEST_STATE = {"jsonrpc": "2.0", "method": "state", "id": None}


class DiodeMeasurement:
    def __init__(self, ip_address, port):
        self.ip_address = ip_address
        self.port = port

        diode_measurement_status = self.send_json_dict(REQUEST_STATE)
        self.current_voltage = diode_measurement_status["result"]["source_voltage"]

    def send_json_dict(self, request_dict):
        """Send a json command to the Diode Measurement JSON-RPC API and reads result.

        The command is converted from a dict to a JSON string

        TODO : Check if command was sent sucessfully (retry if not, handle if still not ok)
        TODO : Check if reply is valid JSON

        Args:
            request_dict (dict): Dict with command to send

        Returns:
            dict: Parsed JSON response
        """
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.connect((self.ip_address, self.port))

            sock.sendall(json.dumps(request_dict).encode("utf-8"))
            response = sock.recv(4096).decode("utf-8")

            return json.loads(response)

    def get_current(self):
        response = self.send_json_dict(REQUEST_STATE)

        return response

    def get_diode_measurement_state(self):
        """Convienience method to get the state of the Diode Measurement

        Returns:
            str: State of Diode Measurement state machine
        """
        return self.send_json_dict(REQUEST_STATE)["result"]["state"]

    def ramp_voltage(self, end_voltage, step_voltage=2.5, waiting_time=0.5):
        """Ramp voltage

        We use the voltage ramp functionality of Diode Measurement, instead
        of manually ramping the voltage.

        Args:
            from_queue (dict): Dictionary containg voltage ramp instructions
        """
        # print(
        #     "Starting ramp from ",
        #     self.current_voltage,
        #     "to",
        #     end_voltage,
        #     "with step size",
        #     step_voltage,
        #     "and waiting time",
        #     waiting_time,
        # )
        end_voltage = float(end_voltage)
        step_voltage = float(step_voltage)

        # Check that SMU is in correct mode where we can use the "change_voltage" method
        if not self.get_diode_measurement_state() == "continuous":
            raise Exception("Diode Measurement not in continuous mode!!!!")

        # Prepare "change_voltage" request for Diode_Measurement
        request_voltage_change = {
            "jsonrpc": "2.0",
            "method": "change_voltage",
            "params": {
                "end_voltage": end_voltage,
                "step_voltage": step_voltage,
                "waiting_time": waiting_time,
            },
            "id": None,
        }
        # Send command to ramp voltage to Diode Measurement
        self.send_json_dict(request_voltage_change)

        # Wait until Diode Measurement is done ramping
        # i.e. the state has gone from "ramping" to "continuous"
        done = False
        while not done:
            diode_measurement_status = self.send_json_dict(REQUEST_STATE)
            self.current_voltage = diode_measurement_status["result"]["source_voltage"]
            if (
                diode_measurement_status["result"]["state"] == "continuous"
                and np.abs(self.current_voltage - end_voltage) < 0.1
            ):
                done = True
            sleep(0.5)
