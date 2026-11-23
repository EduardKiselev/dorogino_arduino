#!/usr/bin/env python3
"""
Чтение веса с датчика по протоколу "9 байт"
Параметры: 14400 бод, 8 бит данных, 1 бит чётности (even), 1 стоп бит
"""

import serial
import struct
import time


def calculate_checksum(data_bytes):
    """Вычисление контрольной суммы пакета"""
    return sum(data_bytes) & 0xFF


def build_read_weight_command(device_address=0x00):
    """
    Построение команды чтения веса (команда $10)

    Формат пакета:
    - Байты 1-3: адрес устройства (с единичным битом чётности)
    - Байт 4: код команды 0x10
    - Байты 5-7: данные (0x00 для чтения)
    - Байт 8: контрольная сумма
    - Байт 9: 0x0D (конец)
    """
    # Адрес устройства (3 байта) с единичным битом чётности
    # Для простоты используем адрес 0x000000
    addr_bytes = [device_address, 0x00, 0x00]

    # Добавляем единичный бит чётности к байтам адреса (bit 7 = 1)
    addr_bytes_with_parity = [b | 0x80 for b in addr_bytes]

    # Код команды и данные (с нулевым битом чётности)
    command = 0x10  # Чтение веса
    data_bytes = [0x00, 0x00, 0x00]  # Для чтения веса данные не нужны

    # Собираем пакет без контрольной суммы
    packet = addr_bytes_with_parity + [command] + data_bytes

    # Вычисляем контрольную сумму
    checksum = calculate_checksum(packet)

    # Добавляем контрольную сумму и байт конца
    packet.append(checksum)
    packet.append(0x0D)

    return bytes(packet)


def parse_weight_response(response):
    """
    Разбор ответа с весов

    Формат ответа:
    - Байты 1-3: адрес устройства
    - Байт 4: код команды (0x10)
    - Байты 5-7: данные (вес в граммах, 24 бита signed integer)
    - Байт 8: контрольная сумма
    - Байт 9: 0x0D

    Формат данных (24 бита):
    V = (-1)^S * ((B1*65536 + B2*256 + B3 - S) xor (8388607*S))
    где S = старший бит B1 (знак)
    """
    if len(response) < 9:
        raise ValueError(f"Недостаточно данных: {len(response)} байт")

    if response[8] != 0x0D:
        raise ValueError(f"Неверный байт конца: {response[8]:02X}")

    # Проверяем контрольную сумму
    expected_checksum = calculate_checksum(response[:8])
    if response[7] != expected_checksum:
        raise ValueError(f"Ошибка контрольной суммы: ожидалось {expected_checksum:02X}, получено {response[7]:02X}")

    # Проверяем код команды
    if response[3] != 0x10:
        # Проверяем на ошибку
        if response[3] == 0x0F:
            error_code = response[4]
            error_codes = {
                0x2C: "Ошибка I2C",
                0xCC: "Ошибка CRC",
                0xCE: "Неверная команда",
                0xFE: "Ошибка формата"
            }
            error_msg = error_codes.get(error_code, f"Неизвестная ошибка: {error_code:02X}")
            raise ValueError(f"Весы вернули ошибку: {error_msg}")
        raise ValueError(f"Неверный код команды: {response[3]:02X}")

    # Извлекаем вес (байты 5-7)
    b1 = response[4] & 0x7F  # Убираем бит чётности
    b2 = response[5]
    b3 = response[6]

    # Определяем знак (старший бит B1)
    s = (b1 >> 7) & 1

    # Вычисляем значение по формуле
    if s == 0:
        # Положительное значение
        weight = b1 * 65536 + b2 * 256 + b3
    else:
        # Отрицательное значение
        b1_clean = b1 & 0x7F
        v = b1_clean * 65536 + b2 * 256 + b3
        weight = -((v - 1) ^ 0x7FFFFF)

    return weight


def read_weight(port='/dev/ttyUSB0', device_address=0x00):
    """
    Чтение веса с датчика

    Args:
        port: последовательный порт (например, '/dev/ttyUSB0')
        device_address: адрес устройства (по умолчанию 0x00)

    Returns:
        int: вес в граммах
    """
    with serial.Serial(
        port=port,
        baudrate=14400,
        bytesize=serial.EIGHTBITS,
        parity=serial.PARITY_EVEN,  # 1 бит чётности (even)
        stopbits=serial.STOPBITS_ONE,
        timeout=2.0
    ) as ser:
        # Очищаем буферы
        ser.reset_input_buffer()
        ser.reset_output_buffer()

        # Строим команду чтения веса
        command = build_read_weight_command(device_address)
        print(f"Отправка команды: {command.hex(' ').upper()}")

        # Отправляем команду
        ser.write(command)
        ser.flush()

        # Ждём ответ
        time.sleep(0.1)

        # Читаем ответ (9 байт)
        response = ser.read(9)

        if len(response) < 9:
            raise TimeoutError(f"Получено только {len(response)} байт из 9")

        print(f"Получен ответ: {response.hex(' ').upper()}")

        # Разбираем вес
        weight_grams = parse_weight_response(response)

        return weight_grams


def main():
    """Пример использования"""
    import sys

    port = sys.argv[1] if len(sys.argv) > 1 else '/dev/ttyUSB0'

    print(f"Чтение веса с порта {port}...")
    print(f"Параметры: 14400 бод, 8E1")
    print()

    try:
        weight_grams = read_weight(port)
        weight_kg = weight_grams / 1000.0

        print(f"\n✅ Вес: {weight_grams} г = {weight_kg:.3f} кг")

    except Exception as e:
        print(f"\n❌ Ошибка: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()
