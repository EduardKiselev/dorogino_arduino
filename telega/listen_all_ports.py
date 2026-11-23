#!/usr/bin/env python3
"""
Прослушивание всех портов для определения протокола весов
"""

import serial
import serial.tools.list_ports
import time


def listen_port(port, baudrate=9600, duration=5):
    """Прослушивание порта на разных скоростях"""
    print(f"\n{'='*60}")
    print(f"Порт: {port}")
    print(f"{'='*60}")

    for baud in [9600, 14400, 19200, 38400, 115200]:
        print(f"\n🔍 Скорость {baud} бод:")
        try:
            with serial.Serial(
                port=port,
                baudrate=baud,
                bytesize=serial.EIGHTBITS,
                parity=serial.PARITY_NONE,
                stopbits=serial.STOPBITS_ONE,
                timeout=1.0
            ) as ser:
                ser.reset_input_buffer()
                start_time = time.time()
                data_count = 0

                while time.time() - start_time < duration:
                    data = ser.read(100)
                    if len(data) > 0:
                        # Пытаемся декодировать как текст
                        try:
                            text = data.decode('ascii', errors='replace')
                            print(f"   📥 [{len(data)} байт] {repr(text)}")
                        except:
                            print(f"   📥 [{len(data)} байт] HEX: {data.hex(' ')}")
                        data_count += len(data)

                if data_count > 0:
                    print(f"   ✅ Получено {data_count} байт")
                    return baud
                else:
                    print(f"   ❌ Нет данных")

        except Exception as e:
            print(f"   ❌ Ошибка: {e}")

    return None


def main():
    import sys

    # Получаем список портов
    ports = serial.tools.list_ports.comports()

    if not ports:
        print("❌ Порты не найдены")
        return

    print("📡 Найденные порты:")
    for port in ports:
        print(f"  {port.device} - {port.description}")

    # Если указан порт в аргументах
    if len(sys.argv) > 1:
        port_name = sys.argv[1]
        print(f"\nИспользуем указанный порт: {port_name}")
        listen_port(port_name, duration=5)
    else:
        # Слушаем все порты
        for port in ports:
            if 'USB' in port.device or 'tty' in port.device:
                found_baud = listen_port(port.device, duration=3)
                if found_baud:
                    print(f"\n🎉 Найдены данные на скорости {found_baud} бод!")


if __name__ == '__main__':
    main()
