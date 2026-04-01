#!/usr/bin/env python3
from __future__ import annotations

import argparse
import math
import socket
import struct
import threading
import time
from dataclasses import dataclass
from typing import Callable, Iterable, List

PACKET_HEARTBEAT = 0
PACKET_HANDSHAKE = 3
PACKET_ACCEL = 4
PACKET_PING_PONG = 10
PACKET_SENSOR_INFO = 15
PACKET_ROTATION_DATA = 17
PACKET_ACK_CONFIG_CHANGE = 24
PACKET_SET_CONFIG_FLAG = 25
PACKET_FLEX_DATA = 26

SENSOR_STATUS_OK = 1
ROTATION_DATA_TYPE_NORMAL = 1

BOARD_GENERIC_NRF = 24
MCU_NRF52 = 9
IMU_LSM6DSV = 13
IMU_ADC_RESISTANCE = 18

TRACKER_DATA_ROTATION = 0
TRACKER_DATA_FLEX_RESISTANCE = 1
TRACKER_DATA_FLEX_ANGLE = 2

TRACKER_POSITIONS = {
    "HEAD": 1,
    "CHEST": 4,
    "WAIST": 5,
    "HIP": 6,
    "LEFT_FOOT": 11,
    "RIGHT_FOOT": 12,
    "LEFT_LOWER_ARM": 13,
    "RIGHT_LOWER_ARM": 14,
    "LEFT_HAND": 17,
    "RIGHT_HAND": 18,
    "LEFT_THUMB_PROXIMAL": 22,
    "LEFT_INDEX_PROXIMAL": 24,
    "LEFT_MIDDLE_PROXIMAL": 27,
    "LEFT_RING_PROXIMAL": 30,
    "LEFT_LITTLE_PROXIMAL": 33,
    "RIGHT_THUMB_PROXIMAL": 37,
    "RIGHT_INDEX_PROXIMAL": 39,
    "RIGHT_MIDDLE_PROXIMAL": 42,
    "RIGHT_RING_PROXIMAL": 45,
    "RIGHT_LITTLE_PROXIMAL": 48,
}

HEADER_STRUCT = struct.Struct(">Iq")
FLOAT_STRUCT = struct.Struct(">f")
PING_STRUCT = struct.Struct(">i")
ACCEL_STRUCT = struct.Struct(">fffB")
ROTATION_STRUCT = struct.Struct(">BBffffB")
SENSOR_INFO_STRUCT = struct.Struct(">BBBHBBB")
ACK_CONFIG_STRUCT = struct.Struct(">BH")


@dataclass(frozen=True)
class SensorSpec:
    sensor_id: int
    name: str
    position_id: int
    sensor_type: int
    tracker_data_type: int
    max_angle_rad: float = 0.0


class BridgeDevice:
    def __init__(
        self,
        label: str,
        host: str,
        port: int,
        sensors: Iterable[SensorSpec],
        emit_frame: Callable[["BridgeDevice", float], None],
        board_type: int = BOARD_GENERIC_NRF,
        imu_type: int = IMU_LSM6DSV,
        mcu_type: int = MCU_NRF52,
        protocol_version: int = 22,
        firmware: str = "pc-bridge-sim",
        verbose: bool = False,
    ) -> None:
        self.label = label
        self.host = host
        self.port = port
        self.sensors = list(sensors)
        self.emit_frame = emit_frame
        self.board_type = board_type
        self.imu_type = imu_type
        self.mcu_type = mcu_type
        self.protocol_version = protocol_version
        self.firmware = firmware
        self.verbose = verbose
        self.packet_number = 0
        self.send_lock = threading.Lock()
        self.running = False
        self.receiver_thread: threading.Thread | None = None
        self.handshake_acknowledged = False
        self.last_handshake_sent = 0.0

        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(("127.0.0.1", 0))
        self.sock.connect((self.host, self.port))
        self.sock.settimeout(0.2)

    @property
    def local_endpoint(self) -> str:
        host, port = self.sock.getsockname()
        return f"{host}:{port}"

    def log(self, message: str) -> None:
        print(f"[{self.label}] {message}")

    def start(self) -> None:
        self.running = True
        self.receiver_thread = threading.Thread(target=self._receiver_loop, name=f"{self.label}-rx", daemon=True)
        self.receiver_thread.start()
        self.send_handshake()

    def stop(self) -> None:
        self.running = False
        if self.receiver_thread is not None:
            self.receiver_thread.join(timeout=1.0)
        self.sock.close()

    def next_packet_number(self) -> int:
        with self.send_lock:
            self.packet_number += 1
            return self.packet_number

    def send_packet(self, packet_id: int, payload: bytes) -> None:
        packet_number = self.next_packet_number()
        frame = HEADER_STRUCT.pack(packet_id, packet_number) + payload
        with self.send_lock:
            self.sock.send(frame)

    def send_handshake(self) -> None:
        firmware_bytes = self.firmware.encode("ascii", errors="strict")
        payload = (
            struct.pack(
                ">IIIIIIIB",
                self.board_type,
                self.imu_type,
                self.mcu_type,
                0,
                0,
                0,
                self.protocol_version,
                len(firmware_bytes) + 1,
            )
            + firmware_bytes
            + b"\x00"
            + b"\x00\x00\x00\x00\x00\x00"
        )
        self.send_packet(PACKET_HANDSHAKE, payload)
        self.last_handshake_sent = time.monotonic()
        self.log(f"sent handshake from {self.local_endpoint} to {self.host}:{self.port}")

    def send_sensor_infos(self) -> None:
        for sensor in self.sensors:
            self.send_sensor_info(sensor)
            time.sleep(0.02)

    def send_sensor_info(self, sensor: SensorSpec) -> None:
        payload = SENSOR_INFO_STRUCT.pack(
            sensor.sensor_id,
            SENSOR_STATUS_OK,
            sensor.sensor_type,
            0,
            1,
            sensor.position_id,
            sensor.tracker_data_type,
        )
        self.send_packet(PACKET_SENSOR_INFO, payload)
        if self.verbose:
            self.log(f"registered sensor {sensor.sensor_id} -> {sensor.name}")

    def send_rotation(self, sensor_id: int, quaternion_xyzw: tuple[float, float, float, float], calibration: int = 0) -> None:
        x, y, z, w = quaternion_xyzw
        payload = ROTATION_STRUCT.pack(
            sensor_id,
            ROTATION_DATA_TYPE_NORMAL,
            x,
            y,
            z,
            w,
            calibration,
        )
        self.send_packet(PACKET_ROTATION_DATA, payload)

    def send_acceleration(self, sensor_id: int, accel_xyz: tuple[float, float, float]) -> None:
        ax, ay, az = accel_xyz
        payload = ACCEL_STRUCT.pack(ax, ay, az, sensor_id)
        self.send_packet(PACKET_ACCEL, payload)

    def send_flex_angle(self, sensor_id: int, angle_rad: float) -> None:
        payload = bytes((sensor_id,)) + FLOAT_STRUCT.pack(angle_rad)
        self.send_packet(PACKET_FLEX_DATA, payload)

    def ack_config_change(self, sensor_id: int, config_type: int) -> None:
        payload = ACK_CONFIG_STRUCT.pack(sensor_id, config_type)
        self.send_packet(PACKET_ACK_CONFIG_CHANGE, payload)

    def send_ping_pong(self, ping_id: int) -> None:
        self.send_packet(PACKET_PING_PONG, PING_STRUCT.pack(ping_id))

    def _receiver_loop(self) -> None:
        while self.running:
            try:
                data = self.sock.recv(2048)
            except socket.timeout:
                continue
            except OSError:
                return

            if len(data) == 64 and data[:1] == b"\x03":
                if not self.handshake_acknowledged:
                    self.handshake_acknowledged = True
                    self.send_sensor_infos()
                if self.verbose:
                    self.log("received handshake ack")
                continue

            if len(data) == 6:
                packet_id = int.from_bytes(data[:4], "big", signed=True)
                if packet_id == PACKET_SENSOR_INFO and self.verbose:
                    self.log(f"received sensor ack for sensor {data[4]}")
                continue

            if len(data) < HEADER_STRUCT.size:
                continue

            packet_id, _packet_number = HEADER_STRUCT.unpack_from(data, 0)
            payload = data[HEADER_STRUCT.size :]
            if packet_id == PACKET_PING_PONG and len(payload) >= PING_STRUCT.size:
                ping_id = PING_STRUCT.unpack_from(payload, 0)[0]
                self.send_ping_pong(ping_id)
            elif packet_id == PACKET_SET_CONFIG_FLAG and len(payload) >= 4:
                sensor_id = payload[0]
                config_type = struct.unpack_from(">H", payload, 1)[0]
                self.ack_config_change(sensor_id, config_type)
                if self.verbose:
                    self.log(f"acknowledged config flag {config_type} for sensor {sensor_id}")
            elif packet_id == PACKET_HEARTBEAT:
                continue
            elif self.verbose:
                self.log(f"ignored server packet {packet_id} ({len(payload)} bytes)")

    def pump_handshake(self) -> None:
        if self.handshake_acknowledged:
            return
        now = time.monotonic()
        if now - self.last_handshake_sent >= 2.0:
            self.send_handshake()


def clamp(value: float, minimum: float, maximum: float) -> float:
    return max(minimum, min(maximum, value))


def quaternion_from_euler_xyz(x_rad: float, y_rad: float, z_rad: float) -> tuple[float, float, float, float]:
    cx = math.cos(x_rad * 0.5)
    sx = math.sin(x_rad * 0.5)
    cy = math.cos(y_rad * 0.5)
    sy = math.sin(y_rad * 0.5)
    cz = math.cos(z_rad * 0.5)
    sz = math.sin(z_rad * 0.5)

    w = cx * cy * cz + sx * sy * sz
    x = sx * cy * cz - cx * sy * sz
    y = cx * sy * cz + sx * cy * sz
    z = cx * cy * sz - sx * sy * cz
    return (x, y, z, w)


def make_glove_device(side: str, host: str, port: int, verbose: bool) -> BridgeDevice:
    if side not in ("left", "right"):
        raise ValueError(f"unsupported glove side {side}")

    is_left = side == "left"
    hand_position = TRACKER_POSITIONS["LEFT_HAND" if is_left else "RIGHT_HAND"]
    thumb = TRACKER_POSITIONS["LEFT_THUMB_PROXIMAL" if is_left else "RIGHT_THUMB_PROXIMAL"]
    index = TRACKER_POSITIONS["LEFT_INDEX_PROXIMAL" if is_left else "RIGHT_INDEX_PROXIMAL"]
    middle = TRACKER_POSITIONS["LEFT_MIDDLE_PROXIMAL" if is_left else "RIGHT_MIDDLE_PROXIMAL"]
    ring = TRACKER_POSITIONS["LEFT_RING_PROXIMAL" if is_left else "RIGHT_RING_PROXIMAL"]
    little = TRACKER_POSITIONS["LEFT_LITTLE_PROXIMAL" if is_left else "RIGHT_LITTLE_PROXIMAL"]

    sensors = [
        SensorSpec(0, f"{side}-hand", hand_position, IMU_LSM6DSV, TRACKER_DATA_ROTATION),
        SensorSpec(1, f"{side}-thumb", thumb, IMU_ADC_RESISTANCE, TRACKER_DATA_FLEX_ANGLE, math.radians(95)),
        SensorSpec(2, f"{side}-index", index, IMU_ADC_RESISTANCE, TRACKER_DATA_FLEX_ANGLE, math.radians(90)),
        SensorSpec(3, f"{side}-middle", middle, IMU_ADC_RESISTANCE, TRACKER_DATA_FLEX_ANGLE, math.radians(90)),
        SensorSpec(4, f"{side}-ring", ring, IMU_ADC_RESISTANCE, TRACKER_DATA_FLEX_ANGLE, math.radians(90)),
        SensorSpec(5, f"{side}-little", little, IMU_ADC_RESISTANCE, TRACKER_DATA_FLEX_ANGLE, math.radians(90)),
    ]

    hand_sign = -1.0 if is_left else 1.0
    phase = 0.0 if is_left else math.pi / 3.0

    def emit(device: BridgeDevice, t: float) -> None:
        pitch = 0.18 * math.sin(t * 0.85 + phase)
        yaw = hand_sign * 0.34 * math.sin(t * 0.45 + phase)
        roll = hand_sign * 0.26 * math.sin(t * 1.10 + phase)
        device.send_rotation(0, quaternion_from_euler_xyz(pitch, yaw, roll))
        device.send_acceleration(
            0,
            (
                0.06 * math.sin(t * 2.7 + phase),
                0.04 * math.cos(t * 2.1 + phase),
                0.98 + 0.02 * math.sin(t * 1.3 + phase),
            ),
        )

        grip = 0.5 + 0.5 * math.sin(t * 1.4 + phase)
        curl_offsets = (0.15, 0.35, 0.55, 0.75, 0.95)
        for sensor, offset in zip(sensors[1:], curl_offsets):
            angle = sensor.max_angle_rad * clamp(0.5 + 0.5 * math.sin(t * 1.8 + offset + phase), 0.0, 1.0)
            if sensor.sensor_id == 1:
                angle = sensor.max_angle_rad * clamp(0.35 + 0.65 * grip, 0.0, 1.0)
            device.send_flex_angle(sensor.sensor_id, angle)

    return BridgeDevice(
        label=f"{side}-glove",
        host=host,
        port=port,
        sensors=sensors,
        emit_frame=emit,
        firmware=f"pc-bridge-sim-{side}-glove",
        verbose=verbose,
    )


def make_rotation_only_device(
    label: str,
    tracker_position_name: str,
    host: str,
    port: int,
    phase: float,
    verbose: bool,
) -> BridgeDevice:
    sensor = SensorSpec(0, label, TRACKER_POSITIONS[tracker_position_name], IMU_LSM6DSV, TRACKER_DATA_ROTATION)

    def emit(device: BridgeDevice, t: float) -> None:
        pitch = 0.10 * math.sin(t * 0.8 + phase)
        yaw = 0.20 * math.sin(t * 0.6 + phase)
        roll = 0.12 * math.sin(t * 1.2 + phase)
        device.send_rotation(0, quaternion_from_euler_xyz(pitch, yaw, roll))
        device.send_acceleration(
            0,
            (
                0.02 * math.sin(t * 2.2 + phase),
                0.02 * math.cos(t * 1.7 + phase),
                0.98,
            ),
        )

    return BridgeDevice(
        label=label,
        host=host,
        port=port,
        sensors=[sensor],
        emit_frame=emit,
        firmware=f"pc-bridge-sim-{label}",
        verbose=verbose,
    )


def build_profile(profile: str, host: str, port: int, verbose: bool) -> List[BridgeDevice]:
    if profile == "left-glove":
        return [make_glove_device("left", host, port, verbose)]
    if profile == "right-glove":
        return [make_glove_device("right", host, port, verbose)]
    if profile == "dual-glove":
        return [
            make_glove_device("left", host, port, verbose),
            make_glove_device("right", host, port, verbose),
        ]
    if profile == "body-pack-4":
        positions = ["HEAD", "CHEST", "WAIST", "LEFT_FOOT"]
    elif profile == "body-pack-8":
        positions = ["HEAD", "CHEST", "WAIST", "HIP", "LEFT_FOOT", "RIGHT_FOOT", "LEFT_LOWER_ARM", "RIGHT_LOWER_ARM"]
    else:
        raise ValueError(f"unsupported profile {profile}")

    devices: List[BridgeDevice] = []
    for index, position in enumerate(positions):
        devices.append(
            make_rotation_only_device(
                label=f"node-{index + 1}-{position.lower()}",
                tracker_position_name=position,
                host=host,
                port=port,
                phase=index * 0.42,
                verbose=verbose,
            )
        )
    return devices


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Synthetic PC bridge for SlimeVR UDP testing.")
    parser.add_argument("--host", default="127.0.0.1", help="SlimeVR server host")
    parser.add_argument("--port", type=int, default=6969, help="SlimeVR server UDP port")
    parser.add_argument(
        "--profile",
        default="left-glove",
        choices=["left-glove", "right-glove", "dual-glove", "body-pack-4", "body-pack-8"],
        help="Synthetic device profile",
    )
    parser.add_argument("--rate", type=float, default=90.0, help="Frame rate per device")
    parser.add_argument("--duration", type=float, default=0.0, help="Run duration in seconds, 0 means until Ctrl+C")
    parser.add_argument("--verbose", action="store_true", help="Print packet-level acknowledgements")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    frame_interval = 1.0 / args.rate
    devices = build_profile(args.profile, args.host, args.port, args.verbose)
    start_time = time.monotonic()
    frame_count = 0

    print(f"Starting profile '{args.profile}' -> {args.host}:{args.port} at {args.rate:.1f} Hz")
    print("Handshake MAC is all-zero on purpose so the simulator can bypass knownDevices during local testing.")
    for device in devices:
        device.start()

    try:
        while True:
            now = time.monotonic()
            elapsed = now - start_time
            if args.duration > 0 and elapsed >= args.duration:
                break

            for device in devices:
                device.pump_handshake()
                if device.handshake_acknowledged:
                    device.emit_frame(device, elapsed)

            frame_count += 1
            target_time = start_time + frame_count * frame_interval
            sleep_time = target_time - time.monotonic()
            if sleep_time > 0:
                time.sleep(sleep_time)
    except KeyboardInterrupt:
        print("Stopping simulator on Ctrl+C")
    finally:
        for device in devices:
            device.stop()

    print(f"Stopped after {frame_count} frames across {len(devices)} device(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
