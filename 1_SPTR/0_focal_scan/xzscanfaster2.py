import numpy as np
import matplotlib.pyplot as plt

from tqdm import tqdm
from time import sleep

from devices.Corvus_VENUS import CorvusController
from devices.RTP164 import RTP164
from devices.DiodeMeasurement import DiodeMeasurement
from devices.PILAS import PILAS

from RsInstrument.RsInstrument import BinFloatFormat

from threading import Thread

#from time import time
import time
from os import getpid


def get_data_from_rs(rs_osci, waveforms, cooroords_indices, c):
    # get data from previous positionv  0..

    # data_bin = rs_osci.rtp.query_bin_block("CHAN1:DATA?")
    # cast from binary 32 bit floats to 1D array of length data/32 bit
    data_bin = rs_osci.handle.query_binary_values(
        "CHAN1:DATA?", datatype="f", is_big_endian=False
    )
    # data_bin = np.frombuffer(data_bin, dtype=np.float32)
    # data_bin = np.reshape(data_bin, (len(data_bin) // 2, 2))
    waveforms[tuple(coords_indices[c])] = data_bin


if __name__ == "__main__":
    corvuscontrol = CorvusController("COM6")
    rs_osci = RTP164("TCPIP::10.0.0.4::inst0::INSTR")
    diode_measurement = DiodeMeasurement("127.0.0.1", 8000)

    device = "zoomin_in_more_tune20_zscan"

    print("PID: ", getpid())

    N_SAMPLES_OSCI =  100
    number_of_points_x = 30 #200
    number_of_points_y = 30 #200
    number_of_points_z = 6 #1

    #x_coords = np.array([43.341380]) + np.linspace(-1, 1, number_of_points_x)
    #y_coords = np.array([30.382280])  + np.linspace(-1, 1, number_of_points_y)
    #z_coords = np.array([22.8]) # + np.linspace(-15, 15, number_of_points_z) 

    x_coords = np.array([43.6313]) + np.linspace(-0.02, 0.02, number_of_points_x)
    y_coords = np.array([30.6933])  + np.linspace(-0.02, 0.02, number_of_points_y)
    z_coords = np.array([20.8]) + np.linspace(-0.5, 3, number_of_points_z) 



    # rs_osci.setup_all_measurements()
    rs_osci.rtp.bin_float_numbers_format = BinFloatFormat.Single_4bytes
    rs_osci.rtp.write_str("EXPort:WAVeform:INCXvalues OFF")
    rs_osci.rtp.write_str("CHANnel1:ARIThmetics AVERage")
    rs_osci.rtp.write_str("EXPort:WAVeform:MULTichannel OFF")
    rs_osci.rtp.write_str("EXPort:WAVeform:RAW OFF")
    rs_osci.rtp.write_str("FORMat:DATA REAL, 32")

    rs_osci.rtp.write_str("ACQuire:COUNt " + str(int(N_SAMPLES_OSCI)))
    coords = np.zeros((number_of_points_x, number_of_points_y, number_of_points_z, 3))

    rs_osci.get_single_acquisition()
    data_bin = rs_osci.rtp.query_bin_or_ascii_float_list("CHAN1:DATA?")

    print(np.shape(data_bin))
    # data_bin = np.reshape(data_bin, (len(data_bin) // 2, 2))

    # data_bin = np.reshape(data_bin, (len(data_bin) // 1, 1))

    data_bin_bckg = data_bin
    waveforms = np.zeros(
        (
            number_of_points_x,
            number_of_points_y,
            number_of_points_z,
            np.shape(data_bin)[0],
        )
    )
    # loop anpassen mit extra dimension für voltage
    # fig, ax = plt.subplots()

    # Move to starting position
    corvuscontrol.move(x_coords[0], y_coords[0], z_coords[0])
    sleep(0.5)

    # rs_osci.prepare_fast_save()
    rs_osci.instrument_status_checking = False

    coords_indices = np.zeros_like(coords)
    coords_indices = np.array(coords_indices, dtype=int)
    for k, z in enumerate(z_coords):
        for i, x in enumerate(x_coords):
            for j, y in enumerate(y_coords):
                coords[i, j, k] = [x, y, z]
                coords_indices[i, j, k] = [i, j, k]
    coords_indices = np.reshape(
        coords_indices,
        (number_of_points_x * number_of_points_y * number_of_points_z, 3),
    )

    corvuscontrol.start_move(x_coords[0], y_coords[0], z_coords[0])
    corvuscontrol.wait_until_move_done(x_coords[0], y_coords[0], z_coords[0])
    rs_osci.get_single_acquisition()
    # t_start = time()
    N_SAMPLES = number_of_points_x * number_of_points_y * number_of_points_z

    with tqdm(
        total=number_of_points_x * number_of_points_y * number_of_points_z
    ) as pbar:
        for c in range(len(coords_indices) - 1):
            # get data from previous position
            p_rtp_data = Thread(
                target=get_data_from_rs,
                args=(rs_osci, waveforms, coords_indices, c),
            )
            p_rtp_data.start()

            # already move to next position
            p_corvus = Thread(
                target=corvuscontrol.start_move,
                args=(coords[tuple(coords_indices[c + 1])]),
            )
            p_corvus.start()

            p_rtp_data.join()

            p_corvus.join()

            if c % 100 == 0:
                pbar.update(100)

            # check if we have arrived at next position and start measurement
            corvuscontrol.wait_until_move_done(*coords[tuple(coords_indices[c + 1])])
            rs_osci.get_single_acquisition()

    # corvuscontrol.move(166, 9.4, 75)
    sleep(0.5)
    rs_osci.get_single_acquisition()
    rs_osci.rtp.query_opc()
    data_bin = rs_osci.rtp.query_bin_or_ascii_float_list("CHAN1:DATA?")
    waveform_background = data_bin
    corvuscontrol.move(x_coords[-1], y_coords[-1], z_coords[-1])

    # waveforms_without_bg = np.array(waveforms[..., 1] - waveform_background[..., 1])

    # Save all data to a .npz
    np.savez(
        "delete_me.npz",
        x_coords=x_coords,
        y_coords=y_coords,
        z_coords=z_coords,
        coords=coords,
        waveforms=waveforms,
        waveform_background=waveform_background,
    )
    #timestamp_date_time_string 
    timestamp = time.strftime("%Y%m%d-%H%M%S")

    #print(np.shape(waveforms))
    fig, ax = plt.subplots()
    data_maximum = np.amax(waveforms, axis=-1)
    cax = ax.imshow(
        1e3
        * data_maximum[
            :, :, 0
        ],  # data_maximum #for x_y scan use data_maximum[:,:,0] for x_z scan use [:,0,:]
        extent=[
            y_coords[0],
            y_coords[-1],
            x_coords[0],
            x_coords[-1],
        ],  # set correct limits ,# for x_y use y,y,x,x for x,z use z,z,x,x
        origin="lower",
        cmap="viridis",
        interpolation="none",
        aspect="equal",
    )
    fig.colorbar(cax, label="Amplitude / mV")
    ax.set_xlabel("Y [mm]")
    ax.set_ylabel("X [mm]")

    fig.savefig("waveform_amplitude_zscan.png", dpi=1000, bbox_inches="tight")

    fig, ax = plt.subplots()
    fig2,ax2 = plt.subplots()
    data_maximum = np.amax(waveforms, axis=-1)
    # plot yz scan with multple z in one plot vs y
    for i in range(number_of_points_z):
        ax.plot(
            y_coords,
            data_maximum[int(len(x_coords)/2.), :, i],
            label="z = " + str(z_coords[i]),
            color=plt.cm.hsv(i / number_of_points_z),
        )
        ax2.plot(
            x_coords,
            data_maximum[:, int(len(y_coords)/2.), i],
            label="z = " + str(z_coords[i]),
            color=plt.cm.hsv(i / number_of_points_z),
        )
    ax.legend()
    ax.set_xlabel("Y [mm]")
    ax.set_ylabel("Amplitude / mV")
    ax.set_title("YZ scan")
    ax.grid()
    plt.savefig(f"YZ_profile_{device}_{timestamp}.svg", bbox_inches="tight")
    ax2.legend()
    ax2.set_xlabel("X [mm]")
    ax2.set_ylabel("Amplitude / mV")
    ax2.set_title("XZ scan")
    ax2.grid()
    plt.savefig(f"XZ_profile_{device}_{timestamp}.svg", bbox_inches="tight")
    plt.show()
