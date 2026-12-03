from RsInstrument.RsInstrument import RsInstrument


class RTP164:
    STATISTICS_KEYS = [
        "AVG",
        "EVTCount",
        "NPEak",
        "PPEak",
        "RELiability",
        "RMS",
        "STDDev",
    ]

    def __init__(self, resource_string="TCPIP::192.168.130.221::INSTR"):
        """Constructor

        Args:
            resource_string (str, optional): TCP IP resource string for Oscilloscope.
                                             Defaults to "TCPIP::192.168.130.221::INSTR".
        """
        self.rtp = self.get_connection(resource_string=resource_string)

        self.handle = self.rtp.get_session_handle()

        # idn = self.rtp.query_str("*IDN?")
        # print("Hello, I am {}".format(idn))

        # rtp.clear_status()

    def get_connection(self, resource_string):
        """Get RsInstrument connection

        Args:
            resource_string (str): TCP IP resource string for Oscilloscope.

        Returns:
            RsInstrument: RsInstrument object to controll the oscilloscope
        """
        try:
            rtp = RsInstrument(resource_string, True, False)
            rtp.visa_timeout = 200000  # Timeout for VISA Read Operations
            rtp.opc_timeout = 150000  # Timeout for opc-synchronised operations
            rtp.instrument_status_checking = True  # Error check after each command
        except Exception as ex:
            print("Error initializing the instrument session:\n" + ex.args[0])
            exit()

        return rtp

    def setup_single_measurement(self, measurement, measurement_number):
        """Setup a MEASurement on the oscilloscope

        Args:
            measurement (str): Type of measurement (see Table 22-6 in RTP 164 manual)
            measurement_number (str): _description_
        """
        meas_string = "MEAS" + str(measurement_number)
        self.rtp.write_str(meas_string + ":SOUR C1W1")
        self.rtp.write_str(meas_string + ":MAIN " + measurement)
        self.rtp.write_str(meas_string + ":STAT:ENAB ON")

        self.rtp.write_str(meas_string + " ON")
        self.rtp.write_str(meas_string + ":CLEar")

        self.rtp.query_opc()

    def setup_all_measurements(self):

        self.setup_single_measurement("MAXimum", 1)
        self.setup_single_measurement("PDEL", 2)
        self.setup_single_measurement("MINimum", 3)
        self.setup_single_measurement("AREa", 4)
        #self.setup_single_measurement("DELay", 4)

    def get_single_statitics(self, measurement):
        results = {}

        for k in self.STATISTICS_KEYS:
            res = self.rtp.query_str(measurement + ":RES:" + k + "?")
            results[k] = float(res)

        return results

    def get_single_acquisition(self):
        
        # self.rtp.write_str("SING")
        self.handle.write("SING")
        self.rtp.query_opc()

    def prepare_fast_save(self):
        self.rtp.write_str("EXPort:WAVeform:FASTexport ON")
        self.rtp.write_str("EXPort:WAVeform:SCOPe WFM")
        self.rtp.write_str("EXPort:WAVeform:SOURce C1W1")
        self.rtp.write_str("EXPort:WAVeform:RAW ON")
        self.rtp.write_str("EXPort:WAVeform:INCXvalues OFF")
        self.rtp.write_str("EXPort:WAVeform:DLOGging OFF")

    def export_waveform_fast(self, file_name):
        file_prefix = "C:\\measurements\\laser-xyz-tct\\"
        self.rtp.write_str(
            "EXPort:WAVeform:NAME " + "'" + file_prefix + file_name + ".bin'"
        )

        self.rtp.write_str("EXPort:WAVeform:SAVE")
        self.rtp.query_opc()

    def get_all_statistics(self, number_of_measurements):
        self.setup_all_measurements()
        self.rtp.write_str("ACQuire:COUNt " + str(int(number_of_measurements)))

        self.rtp.write_str("SING")
        self.rtp.query_opc()

        meas1 = self.get_single_statitics("MEAS1")
        meas2 = self.get_single_statitics("MEAS2")
        meas3 = self.get_single_statitics("MEAS3")
        meas4 = self.get_single_statitics("MEAS4")

        return meas1, meas2, meas3, meas4

    def measure_fast_segmentation(
        self, N_ACQ, file_name, destination_folder, channels=[1, 3]
    ):
        instr = self.rtp

        file_name_osci = "C:\\measurements\\" + file_name

        # file_name = "C:\measurements\Export_Chl1.bin"
        # print("file_name_osci: ", file_name_osci)
        instr.write_str("ACQuire:SEGMented:STATe ON")
        instr.write_str("ACQuire:COUNt " + str(int(N_ACQ)))
        instr.write_str("ACQuire:INTerpolate LINear")

        instr.write_str("RUNSingle")
        instr.query_opc(timeout=30000)

        instr.write_str("EXPort:WAVeform:FASTexport OFF")

        for ch in channels:
            instr.write_str("EXPort:WAVeform:SOURce C" + str(int(ch)) + "W1")
            instr.write_str("CHANnel" + str(int(ch)) + ":ARIThmetics OFF")
        # specify range: complete acq. time
        instr.write_str("EXPort:WAVeform:SCOPe WFM")
        # Enable RAW
        instr.write_str("EXPort:WAVeform:RAW ON")
        # Don't store timestamps
        instr.write_str("EXPort:WAVeform:INCXvalues OFF")
        instr.write_str(f"CHANnel:HISTory:STATe ON")
        instr.write_str("EXPort:WAVeform:DLOGging ON")
        instr.write_str("EXPort:WAVeform:MULTichannel ON")

        # oldest waveform of n acq. has index =(-1)*(n-1)
        instr.write_str(f" CHANnel1:HISTory:STATe ON")

        instr.write_str(f"CHANnel:HISTory:STARt " + str(int(1 - N_ACQ)))
        instr.write_str(f"CHANnel:HISTory:STOP 0")
        instr.write_str(f"CHANnel:HISTory:REPLay OFF")
        instr.write_str("EXPort:WAVeform:NAME " + "'" + file_name_osci + "'")
        print("file_name: ", file_name)
        instr.write_str("CHANnel:HISTory:PLAY")
        # instr.write_str("EXPort:WAVeform:SAVE")
        instr.query_opc(timeout=60000)

        destination_filename = destination_folder + "\\" + file_name

        print("file_name_osci: ", file_name_osci)
        # print("destination_filename: ", destination_filename)
        instr.read_file_from_instrument_to_pc(file_name_osci, destination_filename)
        destination_filename = destination_filename.replace("bin", "Wfm.bin")
        # print("destination_filename: ", destination_filename)
        instr.read_file_from_instrument_to_pc(
            file_name_osci.replace("bin", "Wfm.bin"), destination_filename
        )

        instr.write_str("MMEMory:DELete " + "'" + file_name_osci + "'")
        instr.write_str(
            "MMEMory:DELete  " + "'" + file_name_osci.replace("bin", "Wfm.bin") + "'"
        )

        instr.query_opc(timeout=60000)

        instr.write_str("ACQuire:COUNt 1")
        instr.write_str("ACQuire:SEGMented:STATe OFF")
        instr.write_str("RUN")

        instr.write_str(f"CHANnel:HISTory:STATe OFF")
        instr.write_str("EXPort:WAVeform:DLOGging OFF")
        instr.write_str("EXPort:WAVeform:MULTichannel OFF")
        instr.write_str("EXPort:WAVeform:RAW OFF")
