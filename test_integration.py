#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Integration Test - Интеграционный тест для проверки всей системы

Выполняет:
- Создание тестовой БД
- Импорт минимального набора тестовых данных
- Проверку целостности данных
- Тестирование вспомогательных модулей (utils)
- Удаление тестовой БД

Использование:
    python test_integration.py
"""

import sys
import os

# Настройка кодировки для консоли Windows
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')

# Добавляем папку scripts в PYTHONPATH
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'scripts'))

import sqlite3
import logging
from pathlib import Path
from datetime import datetime
import pandas as pd
from typing import Dict, List

# Импорт модулей проекта
from scripts.db_manager import DatabaseManager
from scripts.utils.date_converter import (
    parse_date, format_date, validate_date_format,
    convert_date_to_iso, is_valid_date
)
from scripts.utils.db_backup import BackupManager
from scripts.utils.data_validator import (
    DataValidator, validate_dataframe_structure,
    check_null_values, check_duplicates
)

# Цвета для вывода
class Colors:
    HEADER = '\033[95m'
    OKBLUE = '\033[94m'
    OKCYAN = '\033[96m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'


def print_header(text: str):
    """Печатает заголовок"""
    print(f"\n{Colors.HEADER}{Colors.BOLD}{'='*70}")
    print(f"{text}")
    print(f"{'='*70}{Colors.ENDC}")


def print_success(text: str):
    """Печатает успешное сообщение"""
    print(f"{Colors.OKGREEN}✓ {text}{Colors.ENDC}")


def print_error(text: str):
    """Печатает ошибку"""
    print(f"{Colors.FAIL}✗ {text}{Colors.ENDC}")


def print_warning(text: str):
    """Печатает предупреждение"""
    print(f"{Colors.WARNING}⚠ {text}{Colors.ENDC}")


def print_info(text: str):
    """Печатает информацию"""
    print(f"{Colors.OKCYAN}  {text}{Colors.ENDC}")


class IntegrationTest:
    """Класс для проведения интеграционного тестирования"""

    def __init__(self):
        """Инициализация тестирования"""
        self.test_dir = Path(__file__).parent / 'test_data'
        self.test_db_path = self.test_dir / 'test_financial.db'
        self.test_backup_dir = self.test_dir / 'backups'
        self.errors: List[str] = []
        self.warnings: List[str] = []
        self.passed_tests = 0
        self.failed_tests = 0

        # Настройка логирования
        self._setup_logging()

    def _setup_logging(self):
        """Настройка логирования для тестов"""
        log_dir = Path(__file__).parent / 'logs'
        log_dir.mkdir(exist_ok=True)

        log_file = log_dir / f'test_integration_{datetime.now().strftime("%Y%m%d_%H%M%S")}.log'

        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(log_file, encoding='utf-8'),
                logging.StreamHandler()
            ]
        )

        self.logger = logging.getLogger('IntegrationTest')
        self.logger.info("="*70)
        self.logger.info("Начало интеграционного тестирования")
        self.logger.info("="*70)

    def setup(self) -> bool:
        """
        Подготовка к тестированию

        Returns:
            True если успешно
        """
        try:
            print_header("ПОДГОТОВКА К ТЕСТИРОВАНИЮ")

            # Создаем директорию для тестов
            self.test_dir.mkdir(exist_ok=True, parents=True)
            self.test_backup_dir.mkdir(exist_ok=True, parents=True)
            print_success(f"Создана директория для тестов: {self.test_dir}")

            # Удаляем старую тестовую БД если существует
            if self.test_db_path.exists():
                self.test_db_path.unlink()
                print_info("Удалена старая тестовая база данных")

            self.logger.info("Подготовка завершена успешно")
            return True

        except Exception as e:
            print_error(f"Ошибка при подготовке: {e}")
            self.logger.error(f"Ошибка при подготовке: {e}", exc_info=True)
            return False

    def test_database_creation(self) -> bool:
        """Тест создания базы данных"""
        try:
            print_header("ТЕСТ 1: Создание базы данных")

            with DatabaseManager(str(self.test_db_path)) as db:
                # Создаем все таблицы
                print_info("Создание таблиц...")
                db.create_all_tables()

                # Проверяем существование таблиц
                tables = db.get_all_tables()
                expected_tables = ['DB_6KX', 'DB_6NX', 'LCR_Combined', 'NSFR_Combined']

                for table in expected_tables:
                    if table in tables:
                        print_success(f"Таблица {table} создана")
                    else:
                        print_error(f"Таблица {table} не найдена")
                        self.failed_tests += 1
                        return False

            # Проверяем что файл БД создан
            if self.test_db_path.exists():
                db_size = self.test_db_path.stat().st_size
                print_success(f"База данных создана: {db_size} байт")
            else:
                print_error("Файл базы данных не создан")
                self.failed_tests += 1
                return False

            self.passed_tests += 1
            self.logger.info("Тест создания БД пройден")
            return True

        except Exception as e:
            print_error(f"Ошибка при тесте создания БД: {e}")
            self.logger.error(f"Ошибка при тесте создания БД: {e}", exc_info=True)
            self.failed_tests += 1
            return False

    def test_data_import(self) -> bool:
        """Тест импорта тестовых данных"""
        try:
            print_header("ТЕСТ 2: Импорт тестовых данных")

            # Создаем тестовые данные
            test_data_6kx = {
                'Date': ['01.01.2023', '02.01.2023', '03.01.2023'],
                'REC_NO': [1, 2, 3],
                'EKP': ['001', '002', '003'],
                'R030': ['980', '980', '980'],
                'R031': ['NV', 'NV', 'NV'],
                'T100': [1000.0, 2000.0, 3000.0]
            }

            test_data_lcr = {
                'Date': ['01.01.2023', '02.01.2023', '03.01.2023'],
                'LCRвв': [105.5, 106.2, 107.1],
                'LCRів': [110.3, 111.0, 112.5],
                'Min_NRM': [100.0, 100.0, 100.0],
                'Target': [110.0, 110.0, 110.0]
            }

            test_data_6nx = {
                'Date': ['01.01.2023', '02.01.2023', '03.01.2023'],
                'REC_NO': [1, 2, 3],
                'EKP': ['001', '002', '003'],
                'R030': ['980', '980', '980'],
                'CUR': ['NV', 'NV', 'NV'],
                'S242': ['1', '1', '1'],
                'S320': ['1', '1', '1'],
                'F083A': ['1', '1', '1'],
                'T100': [5000.0, 6000.0, 7000.0]
            }

            test_data_nsfr = {
                'Date': ['01.01.2023', '02.01.2023', '03.01.2023'],
                'NSFR': [115.5, 116.2, 117.5],
                'Min_NRM': [100.0, 100.0, 100.0],
                'Target': [110.0, 110.0, 110.0]
            }

            with DatabaseManager(str(self.test_db_path)) as db:
                # Импорт DB_6KX
                print_info("Импорт данных DB_6KX...")
                df_6kx = pd.DataFrame(test_data_6kx)
                for _, row in df_6kx.iterrows():
                    db.cursor.execute(
                        "INSERT INTO DB_6KX (Date, REC_NO, EKP, R030, R031, T100) VALUES (?, ?, ?, ?, ?, ?)",
                        (row['Date'], row['REC_NO'], row['EKP'], row['R030'], row['R031'], row['T100'])
                    )
                print_success(f"Импортировано {len(df_6kx)} записей в DB_6KX")

                # Импорт LCR_Combined
                print_info("Импорт данных LCR_Combined...")
                df_lcr = pd.DataFrame(test_data_lcr)
                for _, row in df_lcr.iterrows():
                    db.cursor.execute(
                        "INSERT INTO LCR_Combined (Date, LCRвв, LCRів, Min_NRM, Target) VALUES (?, ?, ?, ?, ?)",
                        (row['Date'], row['LCRвв'], row['LCRів'], row['Min_NRM'], row['Target'])
                    )
                print_success(f"Импортировано {len(df_lcr)} записей в LCR_Combined")

                # Импорт DB_6NX
                print_info("Импорт данных DB_6NX...")
                df_6nx = pd.DataFrame(test_data_6nx)
                for _, row in df_6nx.iterrows():
                    db.cursor.execute(
                        "INSERT INTO DB_6NX (Date, REC_NO, EKP, R030, CUR, S242, S320, F083A, T100) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (row['Date'], row['REC_NO'], row['EKP'], row['R030'], row['CUR'],
                         row['S242'], row['S320'], row['F083A'], row['T100'])
                    )
                print_success(f"Импортировано {len(df_6nx)} записей в DB_6NX")

                # Импорт NSFR_Combined
                print_info("Импорт данных NSFR_Combined...")
                df_nsfr = pd.DataFrame(test_data_nsfr)
                for _, row in df_nsfr.iterrows():
                    db.cursor.execute(
                        "INSERT INTO NSFR_Combined (Date, NSFR, Min_NRM, Target) VALUES (?, ?, ?, ?)",
                        (row['Date'], row['NSFR'], row['Min_NRM'], row['Target'])
                    )
                print_success(f"Импортировано {len(df_nsfr)} записей в NSFR_Combined")

            self.passed_tests += 1
            self.logger.info("Тест импорта данных пройден")
            return True

        except Exception as e:
            print_error(f"Ошибка при тесте импорта данных: {e}")
            self.logger.error(f"Ошибка при тесте импорта данных: {e}", exc_info=True)
            self.failed_tests += 1
            return False

    def test_data_integrity(self) -> bool:
        """Тест проверки целостности данных"""
        try:
            print_header("ТЕСТ 3: Проверка целостности данных")

            with DatabaseManager(str(self.test_db_path)) as db:
                # Проверяем количество записей
                tables_to_check = {
                    'DB_6KX': 3,
                    'DB_6NX': 3,
                    'LCR_Combined': 3,
                    'NSFR_Combined': 3
                }

                for table, expected_count in tables_to_check.items():
                    actual_count = db.get_table_row_count(table)
                    if actual_count == expected_count:
                        print_success(f"{table}: {actual_count} записей (ожидалось {expected_count})")
                    else:
                        print_error(f"{table}: {actual_count} записей (ожидалось {expected_count})")
                        self.failed_tests += 1
                        return False

                # Проверяем структуру данных
                print_info("\nПроверка структуры таблиц...")
                structures = db.get_all_structures()

                for table, structure in structures.items():
                    if structure:
                        print_success(f"{table}: структура корректна ({len(structure)} колонок)")
                    else:
                        print_error(f"{table}: структура не найдена")
                        self.failed_tests += 1
                        return False

                # Проверяем целостность БД
                print_info("\nПроверка целостности базы данных...")
                db.cursor.execute("PRAGMA integrity_check")
                integrity_result = db.cursor.fetchone()

                if integrity_result and integrity_result[0] == 'ok':
                    print_success("Целостность базы данных подтверждена")
                else:
                    print_error(f"Проблема с целостностью БД: {integrity_result}")
                    self.failed_tests += 1
                    return False

            self.passed_tests += 1
            self.logger.info("Тест целостности данных пройден")
            return True

        except Exception as e:
            print_error(f"Ошибка при тесте целостности: {e}")
            self.logger.error(f"Ошибка при тесте целостности: {e}", exc_info=True)
            self.failed_tests += 1
            return False

    def test_utils_modules(self) -> bool:
        """Тест вспомогательных модулей (utils)"""
        try:
            print_header("ТЕСТ 4: Вспомогательные модули (utils)")

            # Тест date_converter
            print_info("Тестирование date_converter...")

            # Валидация дат
            assert validate_date_format('31.12.2023', 'DD.MM.YYYY') == True
            assert validate_date_format('2023-12-31', 'ISO') == True
            assert is_valid_date('31.12.2023') == True
            assert is_valid_date('32.12.2023') == False

            # Конвертация
            iso_date = convert_date_to_iso('31.12.2023')
            assert iso_date == '2023-12-31'

            # Парсинг
            parsed = parse_date('31.12.2023')
            assert parsed.year == 2023 and parsed.month == 12 and parsed.day == 31

            print_success("date_converter: все тесты пройдены")

            # Тест db_backup
            print_info("\nТестирование db_backup...")
            backup_manager = BackupManager(
                str(self.test_db_path),
                str(self.test_backup_dir),
                max_backups=5
            )

            # Создание резервной копии
            backup_path = backup_manager.create_backup()
            if backup_path.exists():
                print_success(f"Резервная копия создана: {backup_path.name}")
            else:
                print_error("Резервная копия не создана")
                self.failed_tests += 1
                return False

            # Список резервных копий
            backups = backup_manager.list_backups()
            if len(backups) > 0:
                print_success(f"Найдено резервных копий: {len(backups)}")
            else:
                print_error("Резервные копии не найдены")
                self.failed_tests += 1
                return False

            print_success("db_backup: все тесты пройдены")

            # Тест data_validator
            print_info("\nТестирование data_validator...")

            test_df = pd.DataFrame({
                'Date': ['01.01.2023', '02.01.2023', '03.01.2023'],
                'Value': [100.0, 200.0, 300.0],
                'Code': ['A', 'B', 'C']
            })

            # Проверка структуры
            is_valid, missing = validate_dataframe_structure(test_df, ['Date', 'Value', 'Code'])
            if is_valid:
                print_success("Валидация структуры DataFrame прошла успешно")
            else:
                print_error(f"Ошибка валидации структуры: {missing}")
                self.failed_tests += 1
                return False

            # Проверка NULL
            null_counts = check_null_values(test_df)
            all_zero = all(count == 0 for count in null_counts.values())
            if all_zero:
                print_success("NULL значения не найдены (ожидаемое поведение)")
            else:
                print_warning(f"Найдены NULL значения: {null_counts}")

            # Проверка дубликатов
            dup_count, _ = check_duplicates(test_df, columns=['Date'])
            if dup_count == 0:
                print_success("Дубликаты не найдены (ожидаемое поведение)")
            else:
                print_warning(f"Найдено дубликатов: {dup_count}")

            print_success("data_validator: все тесты пройдены")

            self.passed_tests += 1
            self.logger.info("Тест utils модулей пройден")
            return True

        except Exception as e:
            print_error(f"Ошибка при тесте utils модулей: {e}")
            self.logger.error(f"Ошибка при тесте utils модулей: {e}", exc_info=True)
            self.failed_tests += 1
            return False

    def cleanup(self) -> bool:
        """
        Очистка после тестирования

        Returns:
            True если успешно
        """
        try:
            print_header("ОЧИСТКА ПОСЛЕ ТЕСТИРОВАНИЯ")

            # Удаляем тестовую БД
            if self.test_db_path.exists():
                self.test_db_path.unlink()
                print_success("Тестовая база данных удалена")

            # Удаляем резервные копии
            if self.test_backup_dir.exists():
                for backup_file in self.test_backup_dir.glob('*'):
                    backup_file.unlink()
                self.test_backup_dir.rmdir()
                print_success("Резервные копии удалены")

            # Удаляем директорию тестов
            if self.test_dir.exists():
                self.test_dir.rmdir()
                print_success("Тестовая директория удалена")

            self.logger.info("Очистка завершена успешно")
            return True

        except Exception as e:
            print_error(f"Ошибка при очистке: {e}")
            self.logger.error(f"Ошибка при очистке: {e}", exc_info=True)
            return False

    def print_summary(self):
        """Печатает итоговый отчет"""
        print_header("ИТОГОВЫЙ ОТЧЕТ")

        total_tests = self.passed_tests + self.failed_tests

        print(f"\nВсего тестов:     {total_tests}")
        print_success(f"Пройдено:         {self.passed_tests}")

        if self.failed_tests > 0:
            print_error(f"Провалено:        {self.failed_tests}")
        else:
            print(f"{Colors.OKGREEN}Провалено:        {self.failed_tests}{Colors.ENDC}")

        if self.warnings:
            print_warning(f"\nПредупреждений:   {len(self.warnings)}")
            for warning in self.warnings:
                print(f"  ⚠ {warning}")

        if self.errors:
            print_error(f"\nОшибок:           {len(self.errors)}")
            for error in self.errors:
                print(f"  ✗ {error}")

        success_rate = (self.passed_tests / total_tests * 100) if total_tests > 0 else 0

        print(f"\n{Colors.BOLD}Успешность:       {success_rate:.1f}%{Colors.ENDC}")

        if self.failed_tests == 0:
            print(f"\n{Colors.OKGREEN}{Colors.BOLD}✓ ВСЕ ТЕСТЫ ПРОЙДЕНЫ УСПЕШНО!{Colors.ENDC}")
        else:
            print(f"\n{Colors.FAIL}{Colors.BOLD}✗ НЕКОТОРЫЕ ТЕСТЫ НЕ ПРОШЛИ{Colors.ENDC}")

        print("="*70 + "\n")

    def run_all_tests(self) -> bool:
        """
        Запускает все тесты

        Returns:
            True если все тесты прошли успешно
        """
        try:
            print(f"{Colors.BOLD}{Colors.HEADER}")
            print("╔═══════════════════════════════════════════════════════════════════╗")
            print("║                                                                   ║")
            print("║           ИНТЕГРАЦИОННОЕ ТЕСТИРОВАНИЕ СИСТЕМЫ                    ║")
            print("║           DataBase_6KX_6NX Integration Tests                     ║")
            print("║                                                                   ║")
            print("╚═══════════════════════════════════════════════════════════════════╝")
            print(f"{Colors.ENDC}\n")

            start_time = datetime.now()

            # Подготовка
            if not self.setup():
                print_error("Ошибка при подготовке к тестированию")
                return False

            # Тест 1: Создание БД
            self.test_database_creation()

            # Тест 2: Импорт данных
            self.test_data_import()

            # Тест 3: Целостность данных
            self.test_data_integrity()

            # Тест 4: Utils модули
            self.test_utils_modules()

            # Очистка
            self.cleanup()

            # Итоги
            end_time = datetime.now()
            duration = end_time - start_time

            print_header("ТЕСТИРОВАНИЕ ЗАВЕРШЕНО")
            print(f"Время выполнения: {duration}")

            self.print_summary()

            self.logger.info("="*70)
            self.logger.info(f"Тестирование завершено. Пройдено: {self.passed_tests}, Провалено: {self.failed_tests}")
            self.logger.info("="*70)

            return self.failed_tests == 0

        except Exception as e:
            print_error(f"Критическая ошибка при тестировании: {e}")
            self.logger.error(f"Критическая ошибка при тестировании: {e}", exc_info=True)
            return False


def main():
    """Главная функция"""
    test = IntegrationTest()
    success = test.run_all_tests()

    # Возвращаем код выхода
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
