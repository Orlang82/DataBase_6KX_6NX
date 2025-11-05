#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Data Validator Module - Модуль для валидации данных

Предоставляет функции для:
- Валидации структуры DataFrame
- Проверки типов данных
- Проверки на NULL значения где не допустимо
- Проверки диапазонов значений
- Проверки дубликатов
"""

import sys
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')

import logging
from typing import List, Dict, Optional, Any, Tuple, Set
import pandas as pd
import numpy as np
from datetime import datetime


# Логгер
logger = logging.getLogger('DataValidator')


class ValidationError(Exception):
    """Исключение для ошибок валидации"""
    pass


class ValidationResult:
    """Класс для хранения результатов валидации"""

    def __init__(self):
        self.is_valid = True
        self.errors: List[str] = []
        self.warnings: List[str] = []
        self.info: Dict[str, Any] = {}

    def add_error(self, message: str):
        """Добавляет ошибку"""
        self.errors.append(message)
        self.is_valid = False
        logger.error(f"Validation Error: {message}")

    def add_warning(self, message: str):
        """Добавляет предупреждение"""
        self.warnings.append(message)
        logger.warning(f"Validation Warning: {message}")

    def add_info(self, key: str, value: Any):
        """Добавляет информацию"""
        self.info[key] = value

    def get_summary(self) -> Dict[str, Any]:
        """Возвращает сводку по валидации"""
        return {
            'is_valid': self.is_valid,
            'error_count': len(self.errors),
            'warning_count': len(self.warnings),
            'errors': self.errors,
            'warnings': self.warnings,
            'info': self.info
        }

    def __str__(self) -> str:
        """Строковое представление результата"""
        status = "✓ ВАЛИДАЦИЯ ПРОШЛА" if self.is_valid else "✗ ВАЛИДАЦИЯ НЕ ПРОШЛА"
        lines = [
            "="*70,
            status,
            "="*70,
            f"Ошибок: {len(self.errors)}",
            f"Предупреждений: {len(self.warnings)}"
        ]

        if self.errors:
            lines.append("\nОшибки:")
            for i, error in enumerate(self.errors, 1):
                lines.append(f"  {i}. {error}")

        if self.warnings:
            lines.append("\nПредупреждения:")
            for i, warning in enumerate(self.warnings, 1):
                lines.append(f"  {i}. {warning}")

        lines.append("="*70)
        return "\n".join(lines)


class DataValidator:
    """
    Класс для комплексной валидации данных
    """

    def __init__(self, strict_mode: bool = False, max_errors: int = 100):
        """
        Инициализация валидатора

        Args:
            strict_mode: Строгий режим (предупреждения становятся ошибками)
            max_errors: Максимальное количество ошибок перед остановкой
        """
        self.strict_mode = strict_mode
        self.max_errors = max_errors
        self.result = ValidationResult()

    def validate_dataframe(
        self,
        df: pd.DataFrame,
        required_columns: Optional[List[str]] = None,
        column_types: Optional[Dict[str, type]] = None,
        nullable_columns: Optional[List[str]] = None,
        unique_columns: Optional[List[str]] = None,
        value_ranges: Optional[Dict[str, Tuple[Any, Any]]] = None
    ) -> ValidationResult:
        """
        Комплексная валидация DataFrame

        Args:
            df: DataFrame для валидации
            required_columns: Обязательные колонки
            column_types: Ожидаемые типы колонок {column: type}
            nullable_columns: Колонки, где допустимы NULL
            unique_columns: Колонки, где должны быть уникальные значения
            value_ranges: Диапазоны значений {column: (min, max)}

        Returns:
            ValidationResult с результатами валидации
        """
        logger.info("Начало комплексной валидации DataFrame")

        self.result = ValidationResult()

        # Базовая валидация
        self._validate_not_empty(df)

        # Валидация структуры
        if required_columns:
            self._validate_required_columns(df, required_columns)

        # Валидация типов данных
        if column_types:
            self._validate_column_types(df, column_types)

        # Валидация NULL значений
        if nullable_columns is not None:
            self._validate_null_values(df, nullable_columns)

        # Валидация уникальности
        if unique_columns:
            self._validate_unique_values(df, unique_columns)

        # Валидация диапазонов
        if value_ranges:
            self._validate_value_ranges(df, value_ranges)

        # Добавляем общую информацию
        self.result.add_info('total_rows', len(df))
        self.result.add_info('total_columns', len(df.columns))
        self.result.add_info('memory_usage_mb', df.memory_usage(deep=True).sum() / 1024 / 1024)

        logger.info(f"Валидация завершена: {'успешно' if self.result.is_valid else 'с ошибками'}")

        return self.result

    def _validate_not_empty(self, df: pd.DataFrame):
        """Проверяет, что DataFrame не пустой"""
        if df is None:
            self.result.add_error("DataFrame is None")
            return

        if df.empty:
            self.result.add_error("DataFrame пустой (нет строк)")

        if len(df.columns) == 0:
            self.result.add_error("DataFrame не имеет колонок")

    def _validate_required_columns(self, df: pd.DataFrame, required_columns: List[str]):
        """Проверяет наличие обязательных колонок"""
        missing_columns = set(required_columns) - set(df.columns)

        if missing_columns:
            self.result.add_error(
                f"Отсутствуют обязательные колонки: {', '.join(missing_columns)}"
            )
        else:
            self.result.add_info('required_columns_present', True)

    def _validate_column_types(self, df: pd.DataFrame, column_types: Dict[str, type]):
        """Проверяет типы данных колонок"""
        for column, expected_type in column_types.items():
            if column not in df.columns:
                continue

            actual_dtype = df[column].dtype

            # Проверка числовых типов
            if expected_type in (int, float):
                if not pd.api.types.is_numeric_dtype(actual_dtype):
                    self.result.add_error(
                        f"Колонка '{column}': ожидается {expected_type.__name__}, "
                        f"получено {actual_dtype}"
                    )
            # Проверка строковых типов
            elif expected_type == str:
                if not pd.api.types.is_string_dtype(actual_dtype) and actual_dtype != object:
                    self.result.add_warning(
                        f"Колонка '{column}': ожидается string, получено {actual_dtype}"
                    )
            # Проверка datetime
            elif expected_type == datetime:
                if not pd.api.types.is_datetime64_any_dtype(actual_dtype):
                    self.result.add_error(
                        f"Колонка '{column}': ожидается datetime, получено {actual_dtype}"
                    )

    def _validate_null_values(self, df: pd.DataFrame, nullable_columns: List[str]):
        """Проверяет NULL значения"""
        # Все колонки, где NULL не допустимы
        non_nullable = set(df.columns) - set(nullable_columns)

        for column in non_nullable:
            null_count = df[column].isna().sum()

            if null_count > 0:
                self.result.add_error(
                    f"Колонка '{column}': найдено {null_count} NULL значений "
                    f"({null_count / len(df) * 100:.2f}%)"
                )

        # Информация о NULL в допустимых колонках
        for column in nullable_columns:
            if column in df.columns:
                null_count = df[column].isna().sum()
                if null_count > 0:
                    self.result.add_info(
                        f'null_count_{column}',
                        f"{null_count} ({null_count / len(df) * 100:.2f}%)"
                    )

    def _validate_unique_values(self, df: pd.DataFrame, unique_columns: List[str]):
        """Проверяет уникальность значений"""
        for column in unique_columns:
            if column not in df.columns:
                continue

            duplicates = df[column].duplicated().sum()

            if duplicates > 0:
                self.result.add_error(
                    f"Колонка '{column}': найдено {duplicates} дубликатов "
                    f"(должна быть уникальной)"
                )
            else:
                self.result.add_info(f'unique_{column}', True)

    def _validate_value_ranges(self, df: pd.DataFrame, value_ranges: Dict[str, Tuple[Any, Any]]):
        """Проверяет диапазоны значений"""
        for column, (min_val, max_val) in value_ranges.items():
            if column not in df.columns:
                continue

            # Пропускаем NULL значения
            column_data = df[column].dropna()

            if len(column_data) == 0:
                continue

            # Проверяем минимум
            if min_val is not None:
                below_min = (column_data < min_val).sum()
                if below_min > 0:
                    actual_min = column_data.min()
                    self.result.add_error(
                        f"Колонка '{column}': {below_min} значений меньше минимума "
                        f"({min_val}). Минимальное значение: {actual_min}"
                    )

            # Проверяем максимум
            if max_val is not None:
                above_max = (column_data > max_val).sum()
                if above_max > 0:
                    actual_max = column_data.max()
                    self.result.add_error(
                        f"Колонка '{column}': {above_max} значений больше максимума "
                        f"({max_val}). Максимальное значение: {actual_max}"
                    )


# Вспомогательные функции для быстрой валидации

def validate_dataframe_structure(
    df: pd.DataFrame,
    required_columns: List[str]
) -> Tuple[bool, List[str]]:
    """
    Быстрая проверка структуры DataFrame

    Args:
        df: DataFrame для проверки
        required_columns: Список обязательных колонок

    Returns:
        (is_valid, missing_columns)
    """
    if df is None or df.empty:
        return False, ["DataFrame пустой или None"]

    missing = list(set(required_columns) - set(df.columns))

    return len(missing) == 0, missing


def validate_data_types(
    df: pd.DataFrame,
    column_types: Dict[str, str]
) -> Tuple[bool, List[str]]:
    """
    Быстрая проверка типов данных

    Args:
        df: DataFrame для проверки
        column_types: Словарь {column: expected_dtype}

    Returns:
        (is_valid, errors)
    """
    errors = []

    for column, expected_type in column_types.items():
        if column not in df.columns:
            errors.append(f"Колонка '{column}' отсутствует")
            continue

        actual_type = str(df[column].dtype)

        if expected_type not in actual_type:
            errors.append(
                f"Колонка '{column}': ожидается {expected_type}, получено {actual_type}"
            )

    return len(errors) == 0, errors


def validate_required_columns(
    df: pd.DataFrame,
    required_columns: List[str]
) -> Tuple[bool, List[str]]:
    """
    Проверяет наличие обязательных колонок

    Args:
        df: DataFrame для проверки
        required_columns: Список обязательных колонок

    Returns:
        (is_valid, missing_columns)
    """
    return validate_dataframe_structure(df, required_columns)


def check_null_values(
    df: pd.DataFrame,
    columns: Optional[List[str]] = None
) -> Dict[str, int]:
    """
    Проверяет количество NULL значений в колонках

    Args:
        df: DataFrame для проверки
        columns: Список колонок для проверки (если None - все колонки)

    Returns:
        Словарь {column: null_count}
    """
    if columns is None:
        columns = df.columns

    null_counts = {}

    for column in columns:
        if column in df.columns:
            null_counts[column] = int(df[column].isna().sum())

    return null_counts


def check_value_ranges(
    df: pd.DataFrame,
    column: str,
    min_value: Optional[float] = None,
    max_value: Optional[float] = None
) -> Dict[str, Any]:
    """
    Проверяет диапазон значений в колонке

    Args:
        df: DataFrame для проверки
        column: Название колонки
        min_value: Минимально допустимое значение
        max_value: Максимально допустимое значение

    Returns:
        Словарь с результатами проверки
    """
    if column not in df.columns:
        return {'error': f"Колонка '{column}' не найдена"}

    data = df[column].dropna()

    result = {
        'column': column,
        'count': len(data),
        'actual_min': float(data.min()) if len(data) > 0 else None,
        'actual_max': float(data.max()) if len(data) > 0 else None,
        'expected_min': min_value,
        'expected_max': max_value,
        'below_min': 0,
        'above_max': 0,
        'is_valid': True
    }

    if len(data) == 0:
        return result

    if min_value is not None:
        result['below_min'] = int((data < min_value).sum())
        if result['below_min'] > 0:
            result['is_valid'] = False

    if max_value is not None:
        result['above_max'] = int((data > max_value).sum())
        if result['above_max'] > 0:
            result['is_valid'] = False

    return result


def check_duplicates(
    df: pd.DataFrame,
    columns: Optional[List[str]] = None,
    keep: str = 'first'
) -> Tuple[int, pd.DataFrame]:
    """
    Проверяет дубликаты в DataFrame

    Args:
        df: DataFrame для проверки
        columns: Колонки для проверки (если None - все колонки)
        keep: Какой дубликат оставить ('first', 'last', False)

    Returns:
        (количество_дубликатов, DataFrame_с_дубликатами)
    """
    if columns:
        duplicates_mask = df.duplicated(subset=columns, keep=keep)
    else:
        duplicates_mask = df.duplicated(keep=keep)

    duplicate_count = duplicates_mask.sum()
    duplicate_rows = df[duplicates_mask]

    return duplicate_count, duplicate_rows


def validate_date_column(
    df: pd.DataFrame,
    column: str,
    date_format: str = '%d.%m.%Y',
    min_date: Optional[str] = None,
    max_date: Optional[str] = None
) -> ValidationResult:
    """
    Валидация колонки с датами

    Args:
        df: DataFrame для проверки
        column: Название колонки с датами
        date_format: Формат даты
        min_date: Минимально допустимая дата
        max_date: Максимально допустимая дата

    Returns:
        ValidationResult
    """
    result = ValidationResult()

    if column not in df.columns:
        result.add_error(f"Колонка '{column}' не найдена")
        return result

    # Проверяем NULL значения
    null_count = df[column].isna().sum()
    if null_count > 0:
        result.add_warning(f"Найдено {null_count} NULL значений в датах")

    # Пытаемся преобразовать в datetime
    try:
        dates = pd.to_datetime(df[column], format=date_format, errors='coerce')
        invalid_dates = dates.isna().sum() - null_count

        if invalid_dates > 0:
            result.add_error(f"Найдено {invalid_dates} некорректных дат")

        # Проверяем диапазон дат
        if min_date:
            min_dt = pd.to_datetime(min_date, format=date_format)
            below_min = (dates < min_dt).sum()
            if below_min > 0:
                result.add_error(f"{below_min} дат меньше минимальной ({min_date})")

        if max_date:
            max_dt = pd.to_datetime(max_date, format=date_format)
            above_max = (dates > max_dt).sum()
            if above_max > 0:
                result.add_error(f"{above_max} дат больше максимальной ({max_date})")

    except Exception as e:
        result.add_error(f"Ошибка при валидации дат: {e}")

    return result


# Пример использования
if __name__ == "__main__":
    # Настройка логирования
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    print("="*70)
    print("Data Validator Module - Тестирование функций")
    print("="*70)

    # Создаем тестовый DataFrame
    test_data = {
        'Date': ['01.01.2023', '02.01.2023', '03.01.2023', 'invalid'],
        'EKP': ['001', '002', '003', '004'],
        'T100': [100.5, 200.3, None, 150.0],
        'REC_NO': [1, 2, 3, 3]  # Дубликат
    }

    df = pd.DataFrame(test_data)

    print("\n[1] Тестовый DataFrame:")
    print(df)

    # Создаем валидатор
    validator = DataValidator()

    # Выполняем валидацию
    print("\n[2] Комплексная валидация:")
    result = validator.validate_dataframe(
        df,
        required_columns=['Date', 'EKP', 'T100'],
        column_types={'EKP': str, 'T100': float},
        nullable_columns=['T100'],
        unique_columns=['REC_NO'],
        value_ranges={'T100': (0, 1000)}
    )

    print(result)

    # Быстрые проверки
    print("\n[3] Быстрые проверки:")

    is_valid, missing = validate_required_columns(df, ['Date', 'EKP', 'Missing'])
    print(f"Обязательные колонки: {'✓' if is_valid else '✗'}")
    if not is_valid:
        print(f"  Отсутствуют: {missing}")

    null_counts = check_null_values(df)
    print(f"\nNULL значения:")
    for col, count in null_counts.items():
        print(f"  {col}: {count}")

    dup_count, _ = check_duplicates(df, columns=['REC_NO'])
    print(f"\nДубликаты в REC_NO: {dup_count}")

    print("\n" + "="*70)
