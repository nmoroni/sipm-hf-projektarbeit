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
    rs_osci.rtp.write_str("CHANnel2:STATe ON") #added
    rs_osci.rtp.write_str("CHANnel3:STATe ON") #added    
    rs_osci.rtp.write_str("ACQuire:COUNt " + str(int(N_SAMPLES_OSCI)))
    rs_osci.rtp.write_str("CHANnel1:WAVeform:STATe ON")  # enable CH1 for transfer
    rs_osci.rtp.write_str("CHANnel2:WAVeform:STATe ON")  # enable CH2 for transfer
    rs_osci.rtp.write_str("CHANnel3:WAVeform:STATe ON")  # enable CH3 for transfer

if __name__ == "__main__":
    #corvuscontrol = CorvusController("COM6")
    rs_osci = RTP164("TCPIP::10.0.0.4::inst0::INSTR")
    diode_measurement = DiodeMeasurement("127.0.0.1", 8000)
    #pilas = PILAS()
    N_SAMPLES_OSCI = 1
    setup_oscilloscope(rs_osci, N_SAMPLES_OSCI)

    #voltages = np.arange(34, 51, 1)
    voltages = [36]
    N_WAVEFORMS = 8000

    rs_osci.rtp.write_str("SING")
    rs_osci.rtp.query_opc()

    example_waveform = rs_osci.rtp.query_bin_or_ascii_float_list("CHAN1:DATA?")
    example_waveform = np.reshape(example_waveform, (-1, 2)) #reshapes alternating values 
    waveform = np.zeros((len(voltages), N_WAVEFORMS, len(example_waveform), 2, 3))

    detector = "Laser_SiPM_Crystal_teflon_wrapped"
    bias_start = int(voltages[0])
    bias_stop = int(voltages[-1])
    #bias_step = int(voltages[1]-voltages[0])
    
    channels = ["CH1", "CH2", "CH3"]

    gain = "High"
    tune = 20
    OD = 1_0
    frequency = "1kHz"
    counts = N_WAVEFORMS

    filename = (
     f"{detector}_"
     f"{bias_start}V_"
     f"OD{OD}_"
     f"{counts}cts_"
     f"{gain}_Gain" )

    for i, voltage in enumerate(voltages):

        diode_measurement.ramp_voltage(voltage, 1, 0.5) 
        #print("Voltage", str(voltage), ", waiting for voltage to settle")
        sleep(0.5) # RC time for voltage to settle

        for k in tqdm(range(N_WAVEFORMS), desc=f"{voltage} V"):
            rs_osci.rtp.write_str("ACQuire:COUNt " + str(int(N_SAMPLES_OSCI)))
            rs_osci.rtp.write_str("SING")
            rs_osci.rtp.query_opc()
    
            data_bin_ch1 = rs_osci.rtp.query_bin_or_ascii_float_list("CHANnel1:DATA?")
            data_bin_ch1 = np.reshape(data_bin_ch1, (-1, 2))   # time, amplitude

            data_bin_ch2 = rs_osci.rtp.query_bin_or_ascii_float_list("CHANnel2:DATA?")
            data_bin_ch2 = np.reshape(data_bin_ch2, (-1, 2))

            data_bin_ch3 = rs_osci.rtp.query_bin_or_ascii_float_list("CHANnel3:DATA?")
            data_bin_ch3 = np.reshape(data_bin_ch3, (-1, 2))

            waveform[i, k, :, 0, 0] = data_bin_ch1[:,0] # CH1 time
            waveform[i, k, :, 1, 0] = data_bin_ch1[:,1] # CH1 amplitude

            waveform[i, k, :, 0, 1] = data_bin_ch2[:,0] # CH2 time
            waveform[i, k, :, 1, 1] = data_bin_ch2[:,1] # CH2 amplitude

            waveform[i, k, :, 0, 2] = data_bin_ch3[:,0] # CH3 time
            waveform[i, k, :, 1, 2] = data_bin_ch3[:,1] # CH3 amplitude
            
            #[voltage index, waveform index, time/amplitude samples, time/amplitudes, channel]
            #[len(voltages), N_WAVEFORMS, len(example_waveform), 2, 2]

            # This is supeR slow bc it saves timestamps and amplitude for all channelS
            # Would be nice to store time array once, then waveform for each channel:
            #  for ch_idx, ch in enumerate(CHANNELS):
            #    data_bin = rs_osci.rtp.query_bin_or_ascii_float_list(f"CHANnel{ch}:DATA:VALues?")
            #    data_bin = np.reshape(data_bin, (-1, 2))

            #    if ch_idx == 0:
            #        time_array[i, k, :] = data_bin[:, 0]  # store time only once, from CH1

            #    waveform[i, k, :, ch_idx] = data_bin[:, 1]  # amplitude per channel
            # Check the DATA vs VALUES thing maybe incompatible

            #also saving the files as compressed files would be great

    np.savez(
        filename + ".npz",
        voltages=voltages,
        channels=channels,
        N_WAVEFORMS=N_WAVEFORMS,
        waveform=waveform,
        detector=detector,
        tune=tune,
        OD=OD,
        frequency=frequency
    )

