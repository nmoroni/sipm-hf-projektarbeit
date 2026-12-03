import numpy as np
import matplotlib.pyplot as plt
from tqdm import tqdm
from time import sleep, time

#from devices.Corvus_VENUS import CorvusController
from devices.RTP164 import RTP164
from devices.DiodeMeasurement import DiodeMeasurement

def setup_oscilloscope(rs_osci, N_SAMPLES_OSCI):
    rs_osci.setup_all_measurements()
    rs_osci.rtp.write_str("FORMat:DATA REAL, 32")
    rs_osci.rtp.write_str("EXPort:WAVeform:INCXvalues ON")
    #rs_osci.rtp.write_str("CHANnel1:ARIThmetics AVERage") #n/a for N_SAMPLES_OSCI=1
    #rs_osci.rtp.write_str("CHANnel2:ARIThmetics AVERage")
    #rs_osci.rtp.write_str("CHANnel3:ARIThmetics AVERage")   #Added for CH3
    rs_osci.rtp.write_str("CHANnel1:STATe ON") #added
    rs_osci.rtp.write_str("CHANnel3:STATe ON") #added    
    rs_osci.rtp.write_str("ACQuire:COUNt " + str(int(N_SAMPLES_OSCI)))
    rs_osci.rtp.write_str("CHANnel1:WAVeform:STATe ON")  # enable CH1 for transfer
    rs_osci.rtp.write_str("CHANnel3:WAVeform:STATe ON")  # enable CH3 for transfer

if __name__ == "__main__":

    rs_osci = RTP164("TCPIP::10.0.0.4::inst0::INSTR")
    diode_measurement = DiodeMeasurement("127.0.0.1", 8000)
    N_SAMPLES_OSCI = 1
    setup_oscilloscope(rs_osci, N_SAMPLES_OSCI)
    voltages = np.arange(34, 51, 1)     #for voltage scans
    # voltages = [39]       #for single voltage
    N_WAVEFORMS = 1500

    rs_osci.rtp.write_str("SING")
    rs_osci.rtp.query_opc()

    example_waveform = rs_osci.rtp.query_bin_or_ascii_float_list("CHAN1:DATA?")
    example_waveform = np.reshape(example_waveform, (-1, 2)) #reshapes alternating values 

    waveform = np.zeros((len(voltages), N_WAVEFORMS, len(example_waveform), 2, 2))

    detector = "SiPM"
    bias_start = int(voltages[0])
    bias_stop = int(voltages[-1])
    bias_step = int(voltages[1]-voltages[0])
    channels = ["CH1", "CH3"]
    tune = 20
    OD = 6
    frequency = "1kHz"
    counts = N_WAVEFORMS
    z_position = 8.165
    alignment = "defocused"
    gain = "HG"

    filename = (
     f"{detector}_"
     f"{bias_start}-{bias_stop}V_"
     f"Tune{tune}_"
     f"OD{OD}_"
     f"{counts}cts_"
     f"Z{z_position}mm_"
     f"{alignment}_"
     f"{gain}"
    )


    for i, voltage in enumerate(tqdm(voltages)):
        diode_measurement.ramp_voltage(voltage, 1, 0.5) 
        #print("Voltage", str(voltage), ", waiting for voltage to settle")
        sleep(0.5) # RC time for voltage to settle

        for k in range(N_WAVEFORMS):

            rs_osci.rtp.write_str("ACQuire:COUNt " + str(int(N_SAMPLES_OSCI)))
            rs_osci.rtp.write_str("SING")
            rs_osci.rtp.query_opc()

            data_bin_ch1 = rs_osci.rtp.query_bin_or_ascii_float_list("CHANnel1:DATA?")
            data_bin_ch1 = np.reshape(data_bin_ch1, (-1, 2))   # time, amplitude

            data_bin_ch3 = rs_osci.rtp.query_bin_or_ascii_float_list("CHANnel3:DATA?")
            data_bin_ch3 = np.reshape(data_bin_ch3, (-1, 2))

            waveform[i, k, :, 0, 0] = data_bin_ch1[:,0] # CH1 time
            waveform[i, k, :, 1, 0] = data_bin_ch1[:,1] # CH1 amplitude

            waveform[i, k, :, 0, 1] = data_bin_ch3[:,0] # CH3 time
            waveform[i, k, :, 1, 1] = data_bin_ch3[:,1] # CH3 amplitude
            
            #[voltage index, waveform index, time/amplitude samples, time/amplitudes, channel]
            #[len(voltages), N_WAVEFORMS, len(example_waveform), 2, 2]

    np.savez(
        filename + ".npz",
        voltages=voltages,
        channels=channels,
        N_WAVEFORMS=N_WAVEFORMS,
        waveform=waveform,
        detector=detector,
        tune=tune,
        OD=OD,
        z_position=z_position,
        alignment=alignment,
        gain=gain,
        frequency=frequency
    )

