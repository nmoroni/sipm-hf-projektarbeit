"""


"""
from pyvisa import ResourceManager, Resource
from ThorlabsPM100 import ThorlabsPM100


# logging.basicConfig(level=logging.DEBUG)


class PM100:
    inst: Resource
    power_meter: ThorlabsPM100

    def __init__(self, visa_resource: str = "USB0::0x1313::0x8072::1921324::INSTR"):
        """Constructor
            Connects to a Thorlabs PM100 power meter via VISA


        Args:
            visa_resource (str, optional): VISA resource. Defaults to PM100 on optical table
        """
        rm = ResourceManager()
        self.inst = rm.open_resource(visa_resource, timeout=10)
        self.power_meter = ThorlabsPM100(inst=self.inst)
        self.power_meter.sense.average.count = 100

    def measure(self) -> float:
        """Measure power

        Returns:
            float : Power in W
        """
        return self.power_meter.read
