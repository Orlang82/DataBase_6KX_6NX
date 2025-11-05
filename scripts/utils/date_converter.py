#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Date Converter Module - Модуль для работы с датами

Предоставляет функции для:
- Конвертации дат между различными форматами
- Валидации дат в формате 'DD.MM.YYYY'
- Обработки некорректных дат
- Парсинга дат из различных источников
"""

import sys
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')

import logging
from datetime import datetime, date
from typing import Optional, Union
from dateutil import parser as date_parser
import re

# Константы форматов дат
DATE_FORMAT_DDMMYYYY = '%d.%m.%Y'
DATE_FORMAT_ISO = '%Y-%m-%d'
DATE_FORMAT_YYYYMMDD = '%Y%m%d'
DATE_FORMAT_DMYYYY_SLASH = '%d/%m/%Y'

# Регулярные выражения для валидации
PATTERN_DDMMYYYY = re.compile(r'^\d{2}\.\d{2}\.\d{4}$')
PATTERN_ISO = re.compile(r'^\d{4}-\d{2}-\d{2}$')

# Логгер
logger = logging.getLogger('DateConverter')


class DateConversionError(Exception):
    """Исключение для ошибок конвертации дат"""
    pass


class DateValidationError(Exception):
    """Исключение для ошибок валидации дат"""
    pass


def validate_date_format(date_string: str, format_type: str = 'DD.MM.YYYY') -> bool:
    """
    Проверяет соответствие строки с датой указанному формату

    Args:
        date_string: Строка с датой для проверки
        format_type: Ожидаемый формат ('DD.MM.YYYY', 'ISO', 'YYYY-MM-DD')

    Returns:
        True если формат корректен, False иначе

    Examples:
        >>> validate_date_format('31.12.2023', 'DD.MM.YYYY')
        True
        >>> validate_date_format('2023-12-31', 'ISO')
        True
        >>> validate_date_format('invalid', 'DD.MM.YYYY')
        False
    """
    if not isinstance(date_string, str):
        return False

    try:
        if format_type in ('DD.MM.YYYY', 'DDMMYYYY'):
            return bool(PATTERN_DDMMYYYY.match(date_string))
        elif format_type in ('ISO', 'YYYY-MM-DD'):
            return bool(PATTERN_ISO.match(date_string))
        else:
            logger.warning(f"Неизвестный формат: {format_type}")
            return False
    except Exception as e:
        logger.error(f"Ошибка при валидации формата даты: {e}")
        return False


def is_valid_date(date_string: str, format_string: str = DATE_FORMAT_DDMMYYYY) -> bool:
    """
    Проверяет, является ли строка корректной датой

    Проверяет не только формат, но и валидность даты
    (например, 32.13.2023 не пройдет проверку)

    Args:
        date_string: Строка с датой
        format_string: Формат даты (по умолчанию '%d.%m.%Y')

    Returns:
        True если дата корректна, False иначе

    Examples:
        >>> is_valid_date('31.12.2023')
        True
        >>> is_valid_date('32.12.2023')
        False
        >>> is_valid_date('31.13.2023')
        False
    """
    if not isinstance(date_string, str):
        return False

    try:
        datetime.strptime(date_string, format_string)
        return True
    except (ValueError, TypeError):
        return False


def parse_date(
    date_input: Union[str, datetime, date],
    input_format: Optional[str] = None,
    fuzzy: bool = False
) -> Optional[datetime]:
    """
    Парсит дату из различных форматов в объект datetime

    Поддерживает:
    - Строки в различных форматах
    - Объекты datetime и date
    - Нечеткий парсинг (fuzzy) для извлечения даты из текста

    Args:
        date_input: Входная дата (строка, datetime или date)
        input_format: Формат входной строки (если None - автоопределение)
        fuzzy: Использовать нечеткий парсинг

    Returns:
        Объект datetime или None при ошибке

    Raises:
        DateConversionError: При невозможности распарсить дату

    Examples:
        >>> parse_date('31.12.2023')
        datetime.datetime(2023, 12, 31, 0, 0)
        >>> parse_date('2023-12-31')
        datetime.datetime(2023, 12, 31, 0, 0)
        >>> parse_date(datetime(2023, 12, 31))
        datetime.datetime(2023, 12, 31, 0, 0)
    """
    try:
        # Если уже datetime
        if isinstance(date_input, datetime):
            return date_input

        # Если date - конвертируем в datetime
        if isinstance(date_input, date):
            return datetime.combine(date_input, datetime.min.time())

        # Если не строка - ошибка
        if not isinstance(date_input, str):
            raise DateConversionError(
                f"Неподдерживаемый тип входных данных: {type(date_input)}"
            )

        # Если задан формат - используем его
        if input_format:
            return datetime.strptime(date_input, input_format)

        # Пробуем стандартные форматы
        formats_to_try = [
            DATE_FORMAT_DDMMYYYY,
            DATE_FORMAT_ISO,
            DATE_FORMAT_YYYYMMDD,
            DATE_FORMAT_DMYYYY_SLASH,
            '%d-%m-%Y',
            '%Y/%m/%d',
        ]

        for fmt in formats_to_try:
            try:
                return datetime.strptime(date_input, fmt)
            except ValueError:
                continue

        # Если не сработало - пробуем dateutil
        if fuzzy:
            return date_parser.parse(date_input, fuzzy=True)
        else:
            return date_parser.parse(date_input)

    except Exception as e:
        error_msg = f"Невозможно распарсить дату '{date_input}': {e}"
        logger.error(error_msg)
        raise DateConversionError(error_msg)


def format_date(
    date_input: Union[str, datetime, date],
    output_format: str = DATE_FORMAT_DDMMYYYY,
    input_format: Optional[str] = None
) -> str:
    """
    Форматирует дату в указанный строковый формат

    Args:
        date_input: Входная дата (строка, datetime или date)
        output_format: Желаемый формат вывода (по умолчанию 'DD.MM.YYYY')
        input_format: Формат входной строки (если None - автоопределение)

    Returns:
        Отформатированная строка с датой

    Raises:
        DateConversionError: При ошибке форматирования

    Examples:
        >>> format_date('2023-12-31', '%d.%m.%Y')
        '31.12.2023'
        >>> format_date('31.12.2023', '%Y-%m-%d')
        '2023-12-31'
        >>> format_date(datetime(2023, 12, 31), '%d/%m/%Y')
        '31/12/2023'
    """
    try:
        # Парсим входную дату
        dt = parse_date(date_input, input_format=input_format)

        if dt is None:
            raise DateConversionError(f"Не удалось распарсить дату: {date_input}")

        # Форматируем в нужный формат
        return dt.strftime(output_format)

    except Exception as e:
        error_msg = f"Ошибка при форматировании даты '{date_input}': {e}"
        logger.error(error_msg)
        raise DateConversionError(error_msg)


def convert_date_to_iso(date_string: str, input_format: str = DATE_FORMAT_DDMMYYYY) -> str:
    """
    Конвертирует дату в ISO формат (YYYY-MM-DD)

    Args:
        date_string: Строка с датой
        input_format: Формат входной строки (по умолчанию '%d.%m.%Y')

    Returns:
        Дата в ISO формате

    Examples:
        >>> convert_date_to_iso('31.12.2023')
        '2023-12-31'
        >>> convert_date_to_iso('31/12/2023', '%d/%m/%Y')
        '2023-12-31'
    """
    return format_date(date_string, DATE_FORMAT_ISO, input_format)


def convert_date_from_iso(iso_date: str, output_format: str = DATE_FORMAT_DDMMYYYY) -> str:
    """
    Конвертирует дату из ISO формата (YYYY-MM-DD) в другой формат

    Args:
        iso_date: Дата в ISO формате
        output_format: Желаемый формат вывода (по умолчанию '%d.%m.%Y')

    Returns:
        Дата в указанном формате

    Examples:
        >>> convert_date_from_iso('2023-12-31')
        '31.12.2023'
        >>> convert_date_from_iso('2023-12-31', '%d/%m/%Y')
        '31/12/2023'
    """
    return format_date(iso_date, output_format, DATE_FORMAT_ISO)


def get_date_range_info(start_date: str, end_date: str) -> dict:
    """
    Получает информацию о диапазоне дат

    Args:
        start_date: Начальная дата (строка)
        end_date: Конечная дата (строка)

    Returns:
        Словарь с информацией о диапазоне

    Examples:
        >>> info = get_date_range_info('01.01.2023', '31.12.2023')
        >>> info['days']
        364
    """
    try:
        dt_start = parse_date(start_date)
        dt_end = parse_date(end_date)

        if dt_start is None or dt_end is None:
            raise DateConversionError("Не удалось распарсить даты")

        delta = dt_end - dt_start

        return {
            'start_date': dt_start,
            'end_date': dt_end,
            'days': delta.days,
            'weeks': delta.days / 7,
            'months': delta.days / 30.44,  # Среднее количество дней в месяце
            'years': delta.days / 365.25,
            'is_valid': delta.days >= 0
        }

    except Exception as e:
        logger.error(f"Ошибка при вычислении диапазона дат: {e}")
        raise DateConversionError(f"Ошибка при вычислении диапазона дат: {e}")


def normalize_date(date_string: str) -> Optional[str]:
    """
    Нормализует дату в стандартный формат DD.MM.YYYY

    Принимает различные форматы и возвращает единый формат

    Args:
        date_string: Строка с датой в произвольном формате

    Returns:
        Дата в формате DD.MM.YYYY или None при ошибке

    Examples:
        >>> normalize_date('2023-12-31')
        '31.12.2023'
        >>> normalize_date('31/12/2023')
        '31.12.2023'
        >>> normalize_date('20231231')
        '31.12.2023'
    """
    try:
        dt = parse_date(date_string)
        if dt:
            return dt.strftime(DATE_FORMAT_DDMMYYYY)
        return None
    except DateConversionError:
        logger.warning(f"Не удалось нормализовать дату: {date_string}")
        return None


def is_leap_year(year: int) -> bool:
    """
    Проверяет, является ли год високосным

    Args:
        year: Год для проверки

    Returns:
        True если високосный, False иначе

    Examples:
        >>> is_leap_year(2024)
        True
        >>> is_leap_year(2023)
        False
    """
    return (year % 4 == 0 and year % 100 != 0) or (year % 400 == 0)


def get_days_in_month(year: int, month: int) -> int:
    """
    Возвращает количество дней в месяце

    Args:
        year: Год
        month: Номер месяца (1-12)

    Returns:
        Количество дней в месяце

    Examples:
        >>> get_days_in_month(2024, 2)
        29
        >>> get_days_in_month(2023, 2)
        28
    """
    if month in [1, 3, 5, 7, 8, 10, 12]:
        return 31
    elif month in [4, 6, 9, 11]:
        return 30
    elif month == 2:
        return 29 if is_leap_year(year) else 28
    else:
        raise ValueError(f"Некорректный номер месяца: {month}")


# Пример использования
if __name__ == "__main__":
    # Настройка логирования
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    print("="*70)
    print("Date Converter Module - Тестирование функций")
    print("="*70)

    # Тестируем валидацию
    test_dates = ['31.12.2023', '2023-12-31', '32.12.2023', 'invalid']
    print("\n[1] Валидация дат:")
    for test_date in test_dates:
        is_valid_dd = validate_date_format(test_date, 'DD.MM.YYYY')
        is_valid_iso = validate_date_format(test_date, 'ISO')
        print(f"  {test_date:15} - DD.MM.YYYY: {is_valid_dd}, ISO: {is_valid_iso}")

    # Тестируем парсинг
    print("\n[2] Парсинг дат:")
    test_formats = ['31.12.2023', '2023-12-31', '31/12/2023', '20231231']
    for test_date in test_formats:
        try:
            parsed = parse_date(test_date)
            print(f"  {test_date:15} -> {parsed}")
        except Exception as e:
            print(f"  {test_date:15} -> ERROR: {e}")

    # Тестируем конвертацию
    print("\n[3] Конвертация форматов:")
    date_str = '31.12.2023'
    print(f"  Исходная дата: {date_str}")
    print(f"  ISO формат: {convert_date_to_iso(date_str)}")
    print(f"  Обратно: {convert_date_from_iso('2023-12-31')}")

    # Тестируем нормализацию
    print("\n[4] Нормализация дат:")
    test_various = ['2023-12-31', '31/12/2023', '20231231']
    for test_date in test_various:
        normalized = normalize_date(test_date)
        print(f"  {test_date:15} -> {normalized}")

    print("\n" + "="*70)
