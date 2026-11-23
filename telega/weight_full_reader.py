#!/usr/bin/env python3
"""
Полное чтение данных с весов по протоколу "9 байт"
Все доступные команды из документации
"""

import serial
import time


def calculate_checksum(data_bytes):
    """Вычисление контрольной суммы"""
    return sum(data_bytes) & 0xFF


def build_command(command_code, device_address=0x00, data=None):
    """Построение команды"""
    if data is None:
        data = [0x00, 0x00, 0x00]

    # Адрес устройства (3 байта) со старшим битом = 1
    addr_bytes = [device_address | 0x80, 0x80, 0x80]

    # Команда и данные
    packet = addr_bytes + [command_code] + data

    # Контрольная сумма
    checksum = calculate_checksum(packet)
    packet.append(checksum)
    packet.append(0x0D)

    return bytes(packet)


def send_command(ser, command_code, data=None, address=0x00):
    """Отправка команды и получение ответа"""
    command = build_command(command_code, address, data)
    ser.reset_input_buffer()
    ser.write(command)
    ser.flush()
    time.sleep(0.1)
    return ser.read(100)


def parse_response(response, expected_command):
    """Разбор ответа"""
    if len(response) < 9:
        return None, f"Недостаточно данных: {len(response)} байт"

    if response[8] != 0x0D:
        return None, f"Неверный байт конца: {response[8]:02X}"

    # Проверяем контрольную сумму
    expected_checksum = calculate_checksum(response[:8])
    if response[7] != expected_checksum:
        return None, f"Ошибка контрольной суммы"

    # Проверяем на ошибку
    if response[3] == 0x0F:
        error_code = response[4]
        error_codes = {
            0x2C: "Ошибка I2C",
            0xCC: "Ошибка CRC",
            0xCE: "Неверная команда",
            0xFE: "Ошибка формата"
        }
        error_msg = error_codes.get(error_code, f"Код {error_code:02X}")
        return None, f"Ошибка: {error_msg}"

    if response[3] != expected_command:
        return None, f"Неверный код команды: {response[3]:02X}"

    return response[4:7], None


def read_weight(port, address=0x00):
    """
    Команда $10 — Чтение веса (граммы)
    Возвращает signed integer в граммах
    """
    with serial.Serial(port, 14400, timeout=2.0,
                       bytesize=serial.EIGHTBITS,
                       parity=serial.PARITY_EVEN,
                       stopbits=serial.STOPBITS_ONE) as ser:
        response = send_command(ser, 0x10, address=address)
        data, error = parse_response(response, 0x10)

        if error:
            raise ValueError(error)

        # Извлекаем вес (24 бита signed)
        b1, b2, b3 = data
        s = (b1 >> 7) & 1

        if s == 0:
            weight = b1 * 65536 + b2 * 256 + b3
        else:
            b1_clean = b1 & 0x7F
            v = b1_clean * 65536 + b2 * 256 + b3
            weight = -((v - 1) ^ 0x7FFFFF)

        return weight


def read_precision_weight(port, address=0x00):
    """
    Команда $18 — Чтение ТОЧНОГО веса (г×10⁻¹)
    Возвращает вес с точностью до 0.1 грамма
    """
    with serial.Serial(port, 14400, timeout=2.0,
                       bytesize=serial.EIGHTBITS,
                       parity=serial.PARITY_EVEN,
                       stopbits=serial.STOPBITS_ONE) as ser:
        response = send_command(ser, 0x18, address=address)
        data, error = parse_response(response, 0x18)

        if error:
            raise ValueError(error)

        b1, b2, b3 = data
        s = (b1 >> 7) & 1

        if s == 0:
            weight = b1 * 65536 + b2 * 256 + b3
        else:
            b1_clean = b1 & 0x7F
            v = b1_clean * 65536 + b2 * 256 + b3
            weight = -((v - 1) ^ 0x7FFFFF)

        return weight / 10.0  # Переводим в граммы


def read_frequency(port, address=0x00):
    """
    Команда $11 — Чтение входной частоты (Гц)
    Возвращает частоту в Гц / 161
    """
    with serial.Serial(port, 14400, timeout=2.0,
                       bytesize=serial.EIGHTBITS,
                       parity=serial.PARITY_EVEN,
                       stopbits=serial.STOPBITS_ONE) as ser:
        response = send_command(ser, 0x11, address=address)
        data, error = parse_response(response, 0x11)

        if error:
            raise ValueError(error)

        b1, b2, b3 = data
        frequency = b1 * 65536 + b2 * 256 + b3

        return frequency / 161.0  # Переводим в Гц


def read_device_id(port, address=0x00):
    """
    Команда $01 — Чтение идентификатора устройства
    Возвращает версию программы
    """
    with serial.Serial(port, 14400, timeout=2.0,
                       bytesize=serial.EIGHTBITS,
                       parity=serial.PARITY_EVEN,
                       stopbits=serial.STOPBITS_ONE) as ser:
        response = send_command(ser, 0x01, address=address)
        data, error = parse_response(response, 0x01)

        if error:
            raise ValueError(error)

        high_version = data[0]
        low_version = data[1]

        return f"{high_version}.{low_version}"


def read_status(port, address=0x00):
    """
    Команда $02 — Чтение регистров статуса
    Возвращает состояние и ошибки
    """
    with serial.Serial(port, 14400, timeout=2.0,
                       bytesize=serial.EIGHTBITS,
                       parity=serial.PARITY_EVEN,
                       stopbits=serial.STOPBITS_ONE) as ser:
        response = send_command(ser, 0x02, address=address)
        data, error = parse_response(response, 0x02)

        if error:
            raise ValueError(error)

        status_byte1 = data[0]
        status_byte2 = data[1]
        error_code = data[2]

        # Разбираем биты статуса
        status = {
            'initialize': bool(status_byte1 & 0x80),
            'fix_w_off': bool(status_byte1 & 0x40),
            'frequency_buffer_off': bool(status_byte1 & 0x20),
            'auto_reset_off': bool(status_byte1 & 0x10),
            'auto_measure': bool(status_byte1 & 0x01),
            'measure_ready': bool(status_byte1 & 0x02),
            'measure_missing': bool(status_byte1 & 0x04),
            'frequency_w_error': bool(status_byte2 & 0x08),
            'frequency_t_error': bool(status_byte2 & 0x10),
            'error_code': error_code
        }

        return status


def read_measurement_state(port, address=0x00):
    """
    Команда $15 — Чтение состояния измерения датчика
    """
    with serial.Serial(port, 14400, timeout=2.0,
                       bytesize=serial.EIGHTBITS,
                       parity=serial.PARITY_EVEN,
                       stopbits=serial.STOPBITS_ONE) as ser:
        response = send_command(ser, 0x15, address=address)
        data, error = parse_response(response, 0x15)

        if error:
            raise ValueError(error)

        return data[0]


def read_eeprom(port, address_eeprom, device_address=0x00):
    """
    Команда $04 — Чтение ячеек ЭРПЗУ (EEPROM)
    """
    with serial.Serial(port, 14400, timeout=2.0,
                       bytesize=serial.EIGHTBITS,
                       parity=serial.PARITY_EVEN,
                       stopbits=serial.STOPBITS_ONE) as ser:
        data_bytes = [address_eeprom, 0x00, 0x00]
        response = send_command(ser, 0x04, data=data_bytes, address=device_address)
        data, error = parse_response(response, 0x04)

        if error:
            raise ValueError(error)

        return data[0]


def read_sensor_address(port, address=0x00):
    """
    Команда $06 — Чтение адреса датчика из EEPROM
    """
    with serial.Serial(port, 14400, timeout=2.0,
                       bytesize=serial.EIGHTBITS,
                       parity=serial.PARITY_EVEN,
                       stopbits=serial.STOPBITS_ONE) as ser:
        response = send_command(ser, 0x06, address=address)
        data, error = parse_response(response, 0x06)

        if error:
            raise ValueError(error)

        return data[0]


def reset_weight(port, address=0x00):
    """
    Команда $14 — Обнуление веса (запоминание текущей частоты как нуля)
    """
    with serial.Serial(port, 14400, timeout=2.0,
                       bytesize=serial.EIGHTBITS,
                       parity=serial.PARITY_EVEN,
                       stopbits=serial.STOPBITS_ONE) as ser:
        response = send_command(ser, 0x14, address=address)
        data, error = parse_response(response, 0x14)

        if error:
            raise ValueError(error)

        return True


def reset_device(port, address=0x00):
    """
    Команда $0A — Рестарт датчика
    """
    with serial.Serial(port, 14400, timeout=2.0,
                       bytesize=serial.EIGHTBITS,
                       parity=serial.PARITY_EVEN,
                       stopbits=serial.STOPBITS_ONE) as ser:
        response = send_command(ser, 0x0A, address=address)
        # Рестарт может не вернуть нормальный ответ
        return True


def read_all(port, address=0x00):
    """Чтение всех доступных параметров"""
    print(f"\n{'='*60}")
    print(f"Чтение всех параметров с порта {port}")
    print(f"Адрес устройства: 0x{address:02X}")
    print(f"{'='*60}\n")

    results = {}

    # Идентификатор
    try:
        device_id = read_device_id(port, address)
        print(f"📋 ID устройства: {device_id}")
        results['device_id'] = device_id
    except Exception as e:
        print(f"❌ ID устройства: {e}")

    # Статус
    try:
        status = read_status(port, address)
        print(f"\n📊 Статус:")
        print(f"   Инициализация: {'✅' if status['initialize'] else '❌'}")
        print(f"   Измерение готово: {'✅' if status['measure_ready'] else '❌'}")
        print(f"   Измерение пропущено: {'⚠️' if status['measure_missing'] else '✅'}")
        print(f"   Ошибка весового датчика: {'⚠️' if status['frequency_w_error'] else '✅'}")
        print(f"   Ошибка датчика температуры: {'⚠️' if status['frequency_t_error'] else '✅'}")
        if status['error_code']:
            print(f"   Код ошибки: 0x{status['error_code']:02X}")
        results['status'] = status
    except Exception as e:
        print(f"❌ Статус: {e}")

    # Вес
    try:
        weight_g = read_weight(port, address)
        weight_kg = weight_g / 1000.0
        print(f"\n⚖️  Вес: {weight_g} г = {weight_kg:.3f} кг")
        results['weight_g'] = weight_g
        results['weight_kg'] = weight_kg
    except Exception as e:
        print(f"❌ Вес: {e}")

    # Точный вес
    try:
        precision_weight = read_precision_weight(port, address)
        print(f"🎯 Точный вес: {precision_weight:.1f} г = {precision_weight/1000:.4f} кг")
        results['precision_weight_g'] = precision_weight
    except Exception as e:
        print(f"❌ Точный вес: {e}")

    # Частота
    try:
        frequency = read_frequency(port, address)
        print(f"📈 Входная частота: {frequency:.2f} Гц")
        results['frequency_hz'] = frequency
    except Exception as e:
        print(f"❌ Частота: {e}")

    # Адрес датчика
    try:
        sensor_address = read_sensor_address(port, address)
        print(f"🔗 Адрес датчика: 0x{sensor_address:02X}")
        results['sensor_address'] = sensor_address
    except Exception as e:
        print(f"❌ Адрес датчика: {e}")

    # Состояние измерения
    try:
        measurement_state = read_measurement_state(port, address)
        print(f"🔬 Состояние измерения: 0x{measurement_state:02X}")
        results['measurement_state'] = measurement_state
    except Exception as e:
        print(f"❌ Состояние измерения: {e}")

    return results


def main():
    import sys

    port = sys.argv[1] if len(sys.argv) > 1 else '/dev/ttyUSB0'
    address = int(sys.argv[2], 16) if len(sys.argv) > 2 else 0x00

    print(f"🔧 Параметры подключения: 14400 бод, 8E1")

    read_all(port, address)


if __name__ == '__main__':
    main()
