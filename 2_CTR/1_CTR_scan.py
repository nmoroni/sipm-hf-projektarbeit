import numpy as np
from tqdm import tqdm
from devices.RTP164 import RTP164 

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
    rs_osci.rtp.write_str("CHAnnel4:STATe ON") #added 
    rs_osci.rtp.write_str("ACQuire:COUNt " + str(int(N_SAMPLES_OSCI)))
    rs_osci.rtp.write_str("CHANnel1:WAVeform:STATe ON")  # enable CH1 for transfer
    rs_osci.rtp.write_str("CHANnel2:WAVeform:STATe ON")  # enable CH2 for transfer
    rs_osci.rtp.write_str("CHANnel3:WAVeform:STATe ON")  # enable CH3 for transfer
    rs_osci.rtp.write_str("CHANnel4:WAVeform:STATe ON")  # enable CH4 for transfer
    rs_osci.rtp.write_str("EXPort:WAVeform:MULTichannel OFF")   
    rs_osci.rtp.write_str("EXPort:WAVeform:FASTexport OFF")

if __name__ == "__main__":
    rs_osci = RTP164("TCPIP::169.254.37.77::INSTR")
    #rs_osci = RTP164("TCPIP::169.254.37.77::inst0::INSTR")
    print(rs_osci.rtp.query("*IDN?"))
    N_SAMPLES_OSCI = 1
    setup_oscilloscope(rs_osci, N_SAMPLES_OSCI)
    voltages = np.arange(34, 51, 1)
    # voltages = [39]
    N_WAVEFORMS = 1500

    rs_osci.rtp.write_str("SING")
    rs_osci.rtp.query_opc()

    #example_waveform = rs_osci.rtp.query_bin_or_ascii_float_list("CHAN1:DATA?")
    #example_waveform = np.reshape(example_waveform, (-1, 2))  # reshapes alternating values
    #waveform = np.zeros((len(voltages), N_WAVEFORMS, len(example_waveform), 2, 4))

    example_waveform = rs_osci.rtp.query_bin_or_ascii_float_list("CHAN1:DATA:VALues?")
    example_waveform = np.reshape(example_waveform, (-1, 2))
    N_POINTS = len(example_waveform)

    # Separate arrays for time and amplitude for each channel
    time_array = np.zeros((len(voltages), N_WAVEFORMS, N_POINTS), dtype=np.float32)
    amplitude = np.zeros((len(voltages), N_WAVEFORMS, N_POINTS, 4), dtype=np.float32)


    #______________________________________

    detector = "CTR_SiPM"
    bias_start = int(voltages[0])
    bias_stop = int(voltages[-1])
    bias_step = int(voltages[1]-voltages[0])
    channels = ["CH1", "CH2", "CH3", "CH4"]
    counts = N_WAVEFORMS

    #_______________________________________

    #CHANNELS = [1, 2, 3, 4] 

    #for i, voltage in enumerate(tqdm(voltages)):
    #    diode_measurement.ramp_voltage(voltage, 1, 0.5)
    #    sleep(0.5)  # RC time for voltage to settle

    #    for k in range(N_WAVEFORMS):
            #rs_osci.rtp.write_str("ACQuire:COUNt " + str(int(N_SAMPLES_OSCI))) see if works without, should be grand
            #rs_osci.rtp.write_str("SING")
            #rs_osci.rtp.query_opc()

            #for ch_idx, ch in enumerate(CHANNELS):
            #    data_bin = rs_osci.rtp.query_bin_or_ascii_float_list(f"CHANnel{ch}:DATA?")
            #    data_bin = np.reshape(data_bin, (-1, 2))  # time, amplitude
#
            #    waveform[i, k, :, 0, ch_idx] = data_bin[:, 0]  # time
            #    waveform[i, k, :, 1, ch_idx] = data_bin[:, 1]  # amplitude

            # [voltage index, waveform index, samples, time/amplitude, channel]
            # [len(voltages), N_WAVEFORMS, len(example_waveform), 2, 4]

    CHANNELS = [1, 2, 3, 4]

    recorded_voltages = np.zeros(len(voltages))

    for i, nominal_voltage in enumerate(voltages):
        print("\n" + "=" * 60)
        actual_voltage = float(input(f"Set the bias (nominal {nominal_voltage} V). Enter actual voltage: "))
        recorded_voltages[i] = actual_voltage

        input("Press ENTER to start acquisition...")
        print(f"Recording {N_WAVEFORMS} waveforms at {actual_voltage:.2f} V")

        for k in tqdm(range(N_WAVEFORMS), desc=f"{actual_voltage:.2f} V"):
            rs_osci.rtp.write_str("SING")
            rs_osci.rtp.query_opc()

            for ch_idx, ch in enumerate(CHANNELS):
                data_bin = rs_osci.rtp.query_bin_or_ascii_float_list(f"CHANnel{ch}:DATA:VALues?")
                data_bin = np.reshape(data_bin, (-1, 2))

                if ch_idx == 0:
                    time_array[i, k, :] = data_bin[:, 0]  # store time only once, from CH1

                amplitude[i, k, :, ch_idx] = data_bin[:, 1]  # amplitude per channel

    bias_start = recorded_voltages[0]
    bias_stop = recorded_voltages[-1]

    filename = (
        f"{detector}_"
        f"{int(recorded_voltages[0])}-{int(recorded_voltages[-1])}V_"
        f"{N_WAVEFORMS}cts"
    )

    np.savez_compressed(
        filename + ".npz",
        voltages=recorded_voltages,
        nominal_voltages=voltages,
        channels=channels,
        N_WAVEFORMS=N_WAVEFORMS,
        time=time_array,
        amplitude=amplitude,
        detector=detector,
        bias_start=bias_start,
        bias_stop=bias_stop,
    )