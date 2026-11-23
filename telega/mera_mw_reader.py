#!/usr/bin/env python3
"""
Чтение веса с весов по протоколу "Мера MW"
Параметры: 9600 бод, 8N1 (без чётности)
"""

import serial
import re
import time


def parse_weight_data(data_str):
    """
    Разбор строки данных от весов Мера MW

    Формат: < 3508219 >+000.476 kg
    или:    < No_Code >+000.475 kg

    Возвращает:
    - code: код товара (или "No_Code")
    - weight_kg: вес в килограммах (float)
    - sign: знак (+ или -)
    - stable: True если вес стабилен
    """
    # Убираем спецсимволы в конце
    data_str = data_str.rstrip()
    if data_str.endswith('\x1e'):
        data_str = data_str[:-1]
    if data_str.endswith('\x0d'):
        data_str = data_str[:-1]

    # Регулярное выражение для разбора
    # Формат: < код >знаквес kg [пробел|S]
    pattern = r'<\s*([^>]+)\s*>\s*([+-])([\d.]+)\s*kg\s*(\s|S)?'
    match = re.match(pattern, data_str)

    if not match:
        raise ValueError(f"Неверный формат данных: {data_str}")

    code = match.group(1).strip()
    sign = match.group(2)
    weight_str = match.group(3)
    stability = match.group(4)

    # Парсим вес
    weight_kg = float(weight_str)
    if sign == '-':
        weight_kg = -weight_kg

    # Определяем стабильность
    stable = stability != 'S'

    return {
        'code': code,
        'weight_kg': weight_kg,
        'weight_g': int(weight_kg * 1000),
        'sign': sign,
        'stable': stable,
        'raw': data_str
    }


def read_weight(port='/dev/ttyUSB0', timeout=5.0, auto_ack=True, baudrate=115200):
    """
    Чтение веса с весов Мера MW

    Args:
        port: последовательный порт
        timeout: таймаут ожидания данных (сек)
        auto_ack: автоматически отправлять подтверждение "!"
        baudrate: скорость (по умолчанию 115200, в документации 9600 как опция)

    Returns:
        dict с данными о весе
    """
    with serial.Serial(
        port=port,
        baudrate=baudrate,
        bytesize=serial.EIGHTBITS,
        parity=serial.PARITY_NONE,  # Без чётности!
        stopbits=serial.STOPBITS_ONE,
        timeout=timeout
    ) as ser:
        # Очищаем буферы
        ser.reset_input_buffer()
        ser.reset_output_buffer()

        # Ждём данные от весов
        line = ser.readline()

        if not line:
            raise TimeoutError("Весы не отправляют данные")

        # Декодируем строку
        data_str = line.decode('ascii', errors='ignore').strip()
        print(f"📥 Получено: {data_str}")

        # Отправляем подтверждение
        if auto_ack:
            ser.write(b'!')
            ser.flush()
            print(f"📤 Подтверждение отправлено: !")

        # Разбираем данные
        result = parse_weight_data(data_str)

        return result


def tare(port='/dev/ttyUSB0', baudrate=115200):
    """
    Тарирование весов (обнуление)
    Отправляет ASCII код 0 (ноль)
    """
    with serial.Serial(
        port=port,
        baudrate=baudrate,
        bytesize=serial.EIGHTBITS,
        parity=serial.PARITY_NONE,
        stopbits=serial.STOPBITS_ONE,
        timeout=1.0
    ) as ser:
        ser.write(b'0')
        ser.flush()
        print("✅ Команда тарирования отправлена")


def continuous_read(port='/dev/ttyUSB0', duration=None, callback=None, baudrate=115200):
    """
    Непрерывное чтение данных с весов

    Args:
        port: последовательный порт
        duration: длительность чтения (сек), None = бесконечно
        callback: функция обратного вызова для каждого чтения
        baudrate: скорость (по умолчанию 115200)
    """
    with serial.Serial(
        port=port,
        baudrate=baudrate,
        bytesize=serial.EIGHTBITS,
        parity=serial.PARITY_NONE,
        stopbits=serial.STOPBITS_ONE,
        timeout=1.0
    ) as ser:
        start_time = time.time()
        ser.reset_input_buffer()

        print(f"🔄 Непрерывное чтение с {port}...")
        print(f"   Нажмите Ctrl+C для остановки\n")

        try:
            while True:
                if duration and (time.time() - start_time) > duration:
                    break

                line = ser.readline()
                if line:
                    data_str = line.decode('ascii', errors='ignore').strip()

                    try:
                        result = parse_weight_data(data_str)

                        # Отправляем подтверждение
                        ser.write(b'!')
                        ser.flush()

                        # Выводим результат
                        status = "✅" if result['stable'] else "⏳"
                        print(f"{status} Код: {result['code']:10s} | "
                              f"Вес: {result['weight_kg']:+8.3f} кг | "
                              f"{'Стабилен' if result['stable'] else 'Нестабилен'}")

                        # Вызываем callback если указан
                        if callback:
                            callback(result)

                    except ValueError as e:
                        print(f"❌ Ошибка разбора: {e}")

        except KeyboardInterrupt:
            print("\n\n⏹ Остановлено пользователем")


def main():
    import sys

    port = sys.argv[1] if len(sys.argv) > 1 else '/dev/ttyUSB0'
    baudrate = 115200  # Фактическая скорость весов (в документации 9600 как опция)

    # Парсим аргументы
    args = [a for a in sys.argv[1:] if not a.startswith('/dev/')]
    if '--baud' in args:
        idx = args.index('--baud')
        if idx + 1 < len(args):
            baudrate = int(args[idx + 1])

    print(f"🔧 Протокол Мера MW")
    print(f"   Параметры: {baudrate} бод, 8N1")
    print(f"   Порт: {port}")
    print()

    # Если указан аргумент --tare, выполняем тарирование
    if '--tare' in sys.argv:
        tare(port, baudrate)
        return

    # Если указан аргумент --continuous, читаем непрерывно
    if '--continuous' in sys.argv:
        continuous_read(port, baudrate=baudrate)
        return

    # Иначе читаем один раз
    try:
        print("⏳ Ожидание данных от весов...")
        print("   (весы должны отправлять данные автоматически при стабильном весе)\n")

        result = read_weight(port, baudrate=baudrate)

        print(f"\n✅ Результат:")
        print(f"   Код товара: {result['code']}")
        print(f"   Вес: {result['weight_kg']:+.3f} кг ({result['weight_g']:+d} г)")
        print(f"   Знак: {result['sign']}")
        print(f"   Стабильность: {'✅ Стабилен' if result['stable'] else '⏳ Нестабилен'}")

    except TimeoutError:
        print("\n❌ Таймаут: весы не отправляют данные")
        print("\n💡 Возможные причины:")
        print("   1. Весы не включены")
        print("   2. Неверный порт (попробуйте /dev/ttyUSB1)")
        print("   3. Не включен режим автоматической передачи")
        print("   4. Вес нестабилен (подождите или положите груз)")

    except Exception as e:
        print(f"\n❌ Ошибка: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()
