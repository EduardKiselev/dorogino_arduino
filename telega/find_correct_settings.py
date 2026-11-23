#!/usr/bin/env python3
"""
Автоматический подбор правильных параметров serial port
Перебирает все комбинации скорости и формата
"""

import serial
import time


def try_settings(port, baudrate, bytesize, parity, stopbits, duration=2):
    """Попытка чтения с указанными параметрами"""
    try:
        with serial.Serial(
            port=port,
            baudrate=baudrate,
            bytesize=bytesize,
            parity=parity,
            stopbits=stopbits,
            timeout=1.0
        ) as ser:
            ser.reset_input_buffer()
            start_time = time.time()
            lines = []

            while time.time() - start_time < duration:
                line = ser.readline()
                if line:
                    try:
                        text = line.decode('ascii', errors='ignore').strip()
                        if text and len(text) > 5:  # Игнорируем пустые и слишком короткие
                            lines.append(text)
                    except:
                        pass

            return lines

    except Exception as e:
        return []


def is_valid_weight_data(text):
    """Проверка, похожи ли данные на формат весов"""
    # Протокол Мера MW
    if '<' in text and '>' in text and 'kg' in text:
        return True
    # Формат с # и +
    if '#' in text and '+' in text:
        return True
    # Просто читаемый текст с цифрами
    if any(c.isdigit() for c in text) and len(text) > 10:
        # Проверяем, нет ли мусорных символов
        valid_chars = sum(1 for c in text if c.isprintable() and c not in '?')
        if valid_chars / len(text) > 0.8:  # Более 80% читаемых символов
            return True
    return False


def scan_all_settings(port):
    """Перебор всех возможных настроек"""
    print(f"\n{'='*70}")
    print(f"Сканирование порта {port}")
    print(f"{'='*70}\n")

    # Скорости для проверки
    baudrates = [2400, 4800, 9600, 19200, 38400, 57600, 115200]

    # Форматы данных
    formats = [
        (serial.EIGHTBITS, serial.PARITY_NONE, serial.STOPBITS_ONE, "8N1"),
        (serial.EIGHTBITS, serial.PARITY_EVEN, serial.STOPBITS_ONE, "8E1"),
        (serial.EIGHTBITS, serial.PARITY_ODD, serial.STOPBITS_ONE, "8O1"),
        (serial.SEVENBITS, serial.PARITY_EVEN, serial.STOPBITS_ONE, "7E1"),
        (serial.SEVENBITS, serial.PARITY_ODD, serial.STOPBITS_ONE, "7O1"),
        (serial.EIGHTBITS, serial.PARITY_NONE, serial.STOPBITS_TWO, "8N2"),
    ]

    found_settings = []

    for baud in baudrates:
        for bytesize, parity, stopbits, format_name in formats:
            settings_str = f"{baud:>6} {format_name}"
            print(f"🔍 {settings_str}...", end=" ", flush=True)

            lines = try_settings(port, baud, bytesize, parity, stopbits, duration=1.5)

            if lines:
                # Проверяем, есть ли валидные данные
                valid_lines = [l for l in lines if is_valid_weight_data(l)]

                if valid_lines:
                    print(f"✅ НАЙДЕНО! ({len(valid_lines)} строк)")
                    print(f"   Пример: {valid_lines[0][:60]}")
                    found_settings.append({
                        'baud': baud,
                        'format': format_name,
                        'bytesize': bytesize,
                        'parity': parity,
                        'stopbits': stopbits,
                        'lines': valid_lines
                    })
                else:
                    # Показываем первые символы для отладки
                    sample = lines[0][:40] if lines[0] else "(пусто)"
                    print(f"⚠️  данные есть, но не распознаны: {repr(sample)}")
            else:
                print("❌ нет данных")

    return found_settings


def main():
    import sys

    port = sys.argv[1] if len(sys.argv) > 1 else '/dev/ttyUSB0'

    print(f"🔧 Поиск правильных параметров для {port}")
    print(f"   Перебираю {7 * 6} комбинаций скорости и формата...\n")

    results = scan_all_settings(port)

    if results:
        print(f"\n{'='*70}")
        print(f"🎉 НАЙДЕНО ПРАВИЛЬНЫХ НАСТРОЕК: {len(results)}")
        print(f"{'='*70}\n")

        for i, settings in enumerate(results, 1):
            print(f"{i}. Скорость: {settings['baud']} бод")
            print(f"   Формат: {settings['format']}")
            print(f"   Примеры данных:")
            for line in settings['lines'][:3]:
                print(f"      {line}")
            print()

        print("💡 Используйте первую найденную настройку для работы с весами")
    else:
        print(f"\n❌ Не найдено подходящих настроек")
        print("\n💡 Возможные проблемы:")
        print("   1. Неверный порт (попробуйте /dev/ttyUSB1)")
        print("   2. Весы не включены")
        print("   3. Проблема с кабелем (плохой контакт, помехи)")
        print("   4. Нестандартные параметры (например, инвертированный сигнал)")


if __name__ == '__main__':
    main()
