#!/usr/bin/env python3
"""
Диагностика весов по протоколу "9 байт"
Пробует разные адреса и выводит сырые данные
"""

import serial
import serial.tools.list_ports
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


def try_read_weight(ser, address):
    """Попытка чтения веса с указанным адресом"""
    command = build_command(0x10, address)
    print(f"\n📤 Адрес {address:02X}: Отправка {command.hex(' ').upper()}")

    ser.reset_input_buffer()
    ser.write(command)
    ser.flush()

    time.sleep(0.2)

    # Читаем все доступные данные
    response = ser.read(100)

    if len(response) == 0:
        print(f"   ❌ Нет ответа")
        return None

    print(f"   📥 Получено {len(response)} байт: {response.hex(' ').upper()}")

    if len(response) >= 9:
        # Проверяем контрольную сумму
        expected_checksum = calculate_checksum(response[:8])
        if response[7] == expected_checksum and response[8] == 0x0D:
            # Извлекаем вес
            b1 = response[4] & 0x7F
            b2 = response[5]
            b3 = response[6]
            s = (b1 >> 7) & 1

            if s == 0:
                weight = b1 * 65536 + b2 * 256 + b3
            else:
                v = b1 * 65536 + b2 * 256 + b3
                weight = -((v - 1) ^ 0x7FFFFF)

            print(f"   ✅ Вес: {weight} г = {weight/1000:.3f} кг")
            return weight

    return None


def try_read_id(ser, address):
    """Чтение идентификатора устройства"""
    command = build_command(0x01, address)
    print(f"\n📤 Чтение ID (адрес {address:02X}): {command.hex(' ').upper()}")

    ser.reset_input_buffer()
    ser.write(command)
    ser.flush()

    time.sleep(0.2)
    response = ser.read(100)

    if len(response) > 0:
        print(f"   📥 Ответ: {response.hex(' ').upper()}")
        return response
    else:
        print(f"   ❌ Нет ответа")
        return None


def scan_addresses(port):
    """Сканирование адресов"""
    print(f"\n{'='*60}")
    print(f"Сканирование адресов на порту {port}")
    print(f"{'='*60}")

    with serial.Serial(
        port=port,
        baudrate=14400,
        bytesize=serial.EIGHTBITS,
        parity=serial.PARITY_EVEN,
        stopbits=serial.STOPBITS_ONE,
        timeout=1.0
    ) as ser:
        # Пробуем адреса от 0 до 15
        for addr in range(16):
            result = try_read_id(ser, addr)
            if result and len(result) >= 9:
                print(f"   🎉 Устройство найдено по адресу 0x{addr:02X}!")
                try_read_weight(ser, addr)
                return addr

        print("\n❌ Устройство не найдено по адресам 0-15")
        return None


def listen_raw_data(port, duration=5):
    """Прослушивание сырых данных с порта"""
    print(f"\n{'='*60}")
    print(f"Прослушивание сырых данных на {port} ({duration} сек)")
    print(f"{'='*60}")

    with serial.Serial(
        port=port,
        baudrate=14400,
        bytesize=serial.EIGHTBITS,
        parity=serial.PARITY_EVEN,
        stopbits=serial.STOPBITS_ONE,
        timeout=1.0
    ) as ser:
        start_time = time.time()
        byte_count = 0

        while time.time() - start_time < duration:
            data = ser.read(100)
            if len(data) > 0:
                print(f"[{time.time() - start_time:.1f}s] Получено {len(data)} байт: {data.hex(' ').upper()}")
                byte_count += len(data)

        if byte_count == 0:
            print("❌ Данные не поступают")
        else:
            print(f"\n✅ Всего получено {byte_count} байт")


def list_serial_ports():
    """Список доступных последовательных портов"""
    print("\n📡 Доступные последовательные порты:")
    print("-" * 60)
    ports = serial.tools.list_ports.comports()

    if not ports:
        print("❌ Порты не найдены")
        return []

    for port in ports:
        print(f"  {port.device}")
        print(f"    Описание: {port.description}")
        print(f"    Производитель: {port.manufacturer}")
        print(f"    VID:PID: {port.vid}:{port.pid}")
        print()

    return [port.device for port in ports]


def main():
    import sys

    # Если порт указан в аргументах
    if len(sys.argv) > 1:
        port = sys.argv[1]
    else:
        # Показываем список портов
        ports = list_serial_ports()
        if not ports:
            sys.exit(1)

        # Используем первый порт
        port = ports[0]
        print(f"Используем порт: {port}")

    print(f"\n🔧 Параметры: 14400 бод, 8E1")

    # Сначала слушаем сырые данные
    listen_raw_data(port, duration=3)

    # Затем сканируем адреса
    found_addr = scan_addresses(port)

    if found_addr is not None:
        print(f"\n🎉 Устройство найдено! Адрес: 0x{found_addr:02X}")
        print(f"Используйте этот адрес в weight_reader_9byte.py")
    else:
        print("\n💡 Возможные проблемы:")
        print("   1. Весы на другом порту")
        print("   2. Весы не включены")
        print("   3. Неверная скорость (попробуйте 9600, 19200, 38400)")
        print("   4. Неверный формат (попробуйте 8N1 вместо 8E1)")


if __name__ == '__main__':
    main()
