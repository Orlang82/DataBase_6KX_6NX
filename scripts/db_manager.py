"""
Database Manager для управления SQLite базой данных liquidity_data.db
Содержит методы для создания и управления таблицами данных по ликвидности
"""

import sys

# Настройка кодировки для консоли Windows
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')

import sqlite3
import logging
import os
from pathlib import Path
from typing import Optional, List, Tuple, Dict
from datetime import datetime


class DatabaseManager:
    """
    Менеджер базы данных для работы с данными ликвидности.
    Реализует context manager для безопасной работы с БД.
    """

    def __init__(self, db_path: Optional[str] = None):
        """
        Инициализация менеджера базы данных

        Args:
            db_path: Путь к файлу базы данных. Если не указан,
                     используется ../database/liquidity_data.db
        """
        if db_path is None:
            # Определяем путь относительно текущего скрипта
            script_dir = Path(__file__).parent
            db_dir = script_dir.parent / 'database'
            db_dir.mkdir(exist_ok=True)
            db_path = db_dir / 'liquidity_data.db'

        self.db_path = str(db_path)
        self.conn: Optional[sqlite3.Connection] = None
        self.cursor: Optional[sqlite3.Cursor] = None

        # Настройка логирования
        self._setup_logging()

        self.logger.info(f"DatabaseManager инициализирован. Путь к БД: {self.db_path}")

    def _setup_logging(self):
        """Настройка логирования для менеджера БД"""
        log_dir = Path(__file__).parent.parent / 'logs'
        log_dir.mkdir(exist_ok=True)

        log_file = log_dir / f'db_manager_{datetime.now().strftime("%Y%m%d")}.log'

        # Создаем логгер
        self.logger = logging.getLogger('DatabaseManager')
        self.logger.setLevel(logging.DEBUG)

        # Очищаем существующие handlers, если они есть
        if self.logger.handlers:
            self.logger.handlers.clear()

        # Файловый handler
        fh = logging.FileHandler(log_file, encoding='utf-8')
        fh.setLevel(logging.DEBUG)

        # Консольный handler
        ch = logging.StreamHandler()
        ch.setLevel(logging.INFO)

        # Формат логирования
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        fh.setFormatter(formatter)
        ch.setFormatter(formatter)

        self.logger.addHandler(fh)
        self.logger.addHandler(ch)

    def __enter__(self):
        """Вход в context manager - открытие соединения с БД"""
        try:
            self.conn = sqlite3.connect(self.db_path)
            self.cursor = self.conn.cursor()
            self.logger.info("Соединение с БД установлено")
            return self
        except sqlite3.Error as e:
            self.logger.error(f"Ошибка при подключении к БД: {e}")
            raise

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Выход из context manager - закрытие соединения"""
        if exc_type is not None:
            self.logger.error(f"Произошла ошибка: {exc_val}")
            if self.conn:
                self.conn.rollback()
                self.logger.info("Транзакция откачена (rollback)")
        else:
            if self.conn:
                self.conn.commit()
                self.logger.info("Транзакция зафиксирована (commit)")

        if self.cursor:
            self.cursor.close()
        if self.conn:
            self.conn.close()
            self.logger.info("Соединение с БД закрыто")

    # ==================== МЕТОДЫ СОЗДАНИЯ ТАБЛИЦ ====================

    def create_table_db_6kx(self):
        """
        Создает таблицу DB_6KX для хранения данных из файлов 6КХ

        Структура:
            - Date (TEXT, PRIMARY KEY) - дата в формате 'DD.MM.YYYY'
            - REC_NO (INTEGER) - номер записи
            - EKP (TEXT) - код ЕКП
            - R030 (TEXT) - код валюты
            - R031 (TEXT) - тип валюты (NV/FCY)
            - T100 (REAL) - значение показателя
        """
        try:
            sql = """
            CREATE TABLE IF NOT EXISTS DB_6KX (
                Date TEXT PRIMARY KEY,
                REC_NO INTEGER,
                EKP TEXT NOT NULL,
                R030 TEXT,
                R031 TEXT,
                T100 REAL
            )
            """
            self.cursor.execute(sql)
            self.logger.info("Таблица DB_6KX создана или уже существует")

            # Создаем индексы для оптимизации запросов
            self.cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_db_6kx_ekp
                ON DB_6KX(EKP)
            """)
            self.cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_db_6kx_date
                ON DB_6KX(Date)
            """)
            self.logger.info("Индексы для DB_6KX созданы")

        except sqlite3.Error as e:
            self.logger.error(f"Ошибка при создании таблицы DB_6KX: {e}")
            raise

    def create_table_db_6nx(self):
        """
        Создает таблицу DB_6NX для хранения данных из файлов 6NX

        Структура:
            - Date (TEXT) - дата в формате 'DD.MM.YYYY'
            - REC_NO (INTEGER) - номер записи
            - EKP (TEXT) - код ЕКП
            - R030 (TEXT) - код валюты
            - CUR (TEXT) - тип валюты (NV/FCY)
            - S242 (TEXT) - показатель S242
            - S320 (TEXT) - показатель S320
            - F083A (TEXT) - показатель F083A
            - T100 (REAL) - значение показателя
            PRIMARY KEY: составной ключ (Date, REC_NO)
        """
        try:
            sql = """
            CREATE TABLE IF NOT EXISTS DB_6NX (
                Date TEXT NOT NULL,
                REC_NO INTEGER NOT NULL,
                EKP TEXT NOT NULL,
                R030 TEXT,
                CUR TEXT,
                S242 TEXT,
                S320 TEXT,
                F083A TEXT,
                T100 REAL,
                PRIMARY KEY (Date, REC_NO)
            )
            """
            self.cursor.execute(sql)
            self.logger.info("Таблица DB_6NX создана или уже существует")

            # Создаем индексы
            self.cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_db_6nx_ekp
                ON DB_6NX(EKP)
            """)
            self.cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_db_6nx_date
                ON DB_6NX(Date)
            """)
            self.logger.info("Индексы для DB_6NX созданы")

        except sqlite3.Error as e:
            self.logger.error(f"Ошибка при создании таблицы DB_6NX: {e}")
            raise

    def create_table_lcr_combined(self):
        """
        Создает таблицу LCR_Combined для хранения агрегированных данных LCR

        Структура:
            - Date (TEXT, PRIMARY KEY) - дата в формате 'DD.MM.YYYY'
            - LCRвв (REAL) - показатель LCR в национальной валюте
            - LCRів (REAL) - показатель LCR в иностранной валюте
            - Min_NRM (REAL) - минимальное нормативное значение (обычно 100)
            - Target (REAL) - целевое значение (обычно 110)
        """
        try:
            sql = """
            CREATE TABLE IF NOT EXISTS LCR_Combined (
                Date TEXT PRIMARY KEY,
                LCRвв REAL,
                LCRів REAL,
                Min_NRM REAL DEFAULT 100.0,
                Target REAL DEFAULT 110.0
            )
            """
            self.cursor.execute(sql)
            self.logger.info("Таблица LCR_Combined создана или уже существует")

            # Создаем индекс по дате
            self.cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_lcr_date
                ON LCR_Combined(Date)
            """)
            self.logger.info("Индекс для LCR_Combined создан")

        except sqlite3.Error as e:
            self.logger.error(f"Ошибка при создании таблицы LCR_Combined: {e}")
            raise

    def create_table_nsfr_combined(self):
        """
        Создает таблицу NSFR_Combined для хранения агрегированных данных NSFR

        Структура:
            - Date (TEXT, PRIMARY KEY) - дата в формате 'DD.MM.YYYY'
            - NSFR (REAL) - показатель NSFR
            - Min_NRM (REAL) - минимальное нормативное значение (обычно 100)
            - Target (REAL) - целевое значение (обычно 110)
        """
        try:
            sql = """
            CREATE TABLE IF NOT EXISTS NSFR_Combined (
                Date TEXT PRIMARY KEY,
                NSFR REAL,
                Min_NRM REAL DEFAULT 100.0,
                Target REAL DEFAULT 110.0
            )
            """
            self.cursor.execute(sql)
            self.logger.info("Таблица NSFR_Combined создана или уже существует")

            # Создаем индекс по дате
            self.cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_nsfr_date
                ON NSFR_Combined(Date)
            """)
            self.logger.info("Индекс для NSFR_Combined создан")

        except sqlite3.Error as e:
            self.logger.error(f"Ошибка при создании таблицы NSFR_Combined: {e}")
            raise

    def create_all_tables(self):
        """Создает все таблицы в базе данных"""
        self.logger.info("Начало создания всех таблиц")

        try:
            self.create_table_db_6kx()
            self.create_table_db_6nx()
            self.create_table_lcr_combined()
            self.create_table_nsfr_combined()

            self.logger.info("Все таблицы успешно созданы")

        except Exception as e:
            self.logger.error(f"Ошибка при создании таблиц: {e}")
            raise

    # ==================== МЕТОДЫ ПРОВЕРКИ СУЩЕСТВОВАНИЯ ====================

    def table_exists(self, table_name: str) -> bool:
        """
        Проверяет существование таблицы в БД

        Args:
            table_name: Название таблицы для проверки

        Returns:
            True если таблица существует, False иначе
        """
        try:
            sql = """
            SELECT name FROM sqlite_master
            WHERE type='table' AND name=?
            """
            self.cursor.execute(sql, (table_name,))
            result = self.cursor.fetchone()

            exists = result is not None
            self.logger.debug(f"Таблица {table_name}: {'существует' if exists else 'не существует'}")

            return exists

        except sqlite3.Error as e:
            self.logger.error(f"Ошибка при проверке существования таблицы {table_name}: {e}")
            raise

    def check_all_tables(self) -> Dict[str, bool]:
        """
        Проверяет существование всех основных таблиц

        Returns:
            Словарь с результатами проверки каждой таблицы
        """
        tables = ['DB_6KX', 'DB_6NX', 'LCR_Combined', 'NSFR_Combined']
        results = {}

        for table in tables:
            results[table] = self.table_exists(table)

        self.logger.info(f"Проверка таблиц: {results}")
        return results

    def get_all_tables(self) -> List[str]:
        """
        Получает список всех таблиц в базе данных

        Returns:
            Список названий таблиц
        """
        try:
            sql = """
            SELECT name FROM sqlite_master
            WHERE type='table'
            ORDER BY name
            """
            self.cursor.execute(sql)
            tables = [row[0] for row in self.cursor.fetchall()]

            self.logger.info(f"Найдено таблиц в БД: {len(tables)}")
            self.logger.debug(f"Список таблиц: {tables}")

            return tables

        except sqlite3.Error as e:
            self.logger.error(f"Ошибка при получении списка таблиц: {e}")
            raise

    # ==================== МЕТОДЫ ПОЛУЧЕНИЯ СТРУКТУРЫ ====================

    def get_table_structure(self, table_name: str) -> List[Tuple]:
        """
        Получает структуру таблицы (список колонок и их типы)

        Args:
            table_name: Название таблицы

        Returns:
            Список кортежей с информацией о колонках
            Формат: (cid, name, type, notnull, dflt_value, pk)
        """
        try:
            sql = f"PRAGMA table_info({table_name})"
            self.cursor.execute(sql)
            structure = self.cursor.fetchall()

            self.logger.info(f"Получена структура таблицы {table_name}")
            self.logger.debug(f"Колонок в таблице {table_name}: {len(structure)}")

            return structure

        except sqlite3.Error as e:
            self.logger.error(f"Ошибка при получении структуры таблицы {table_name}: {e}")
            raise

    def get_all_structures(self) -> Dict[str, List[Tuple]]:
        """
        Получает структуры всех основных таблиц

        Returns:
            Словарь {table_name: structure}
        """
        tables = ['DB_6KX', 'DB_6NX', 'LCR_Combined', 'NSFR_Combined']
        structures = {}

        for table in tables:
            if self.table_exists(table):
                structures[table] = self.get_table_structure(table)
            else:
                structures[table] = None
                self.logger.warning(f"Таблица {table} не существует")

        return structures

    def print_table_structure(self, table_name: str):
        """
        Выводит структуру таблицы в читаемом формате

        Args:
            table_name: Название таблицы
        """
        if not self.table_exists(table_name):
            print(f"Таблица {table_name} не существует")
            return

        structure = self.get_table_structure(table_name)

        print(f"\n{'='*70}")
        print(f"Структура таблицы: {table_name}")
        print(f"{'='*70}")
        print(f"{'№':<5} {'Название':<20} {'Тип':<15} {'NOT NULL':<10} {'PK':<5}")
        print(f"{'-'*70}")

        for col in structure:
            cid, name, col_type, notnull, dflt_value, pk = col
            print(f"{cid:<5} {name:<20} {col_type:<15} {'YES' if notnull else 'NO':<10} {'YES' if pk else 'NO':<5}")

        print(f"{'='*70}\n")

    def print_all_structures(self):
        """Выводит структуры всех основных таблиц"""
        tables = ['DB_6KX', 'DB_6NX', 'LCR_Combined', 'NSFR_Combined']

        for table in tables:
            if self.table_exists(table):
                self.print_table_structure(table)
            else:
                print(f"\nТаблица {table} не существует\n")

    # ==================== ВСПОМОГАТЕЛЬНЫЕ МЕТОДЫ ====================

    def get_table_row_count(self, table_name: str) -> int:
        """
        Получает количество строк в таблице

        Args:
            table_name: Название таблицы

        Returns:
            Количество строк
        """
        try:
            sql = f"SELECT COUNT(*) FROM {table_name}"
            self.cursor.execute(sql)
            count = self.cursor.fetchone()[0]

            self.logger.info(f"Таблица {table_name}: {count} строк")
            return count

        except sqlite3.Error as e:
            self.logger.error(f"Ошибка при подсчете строк в таблице {table_name}: {e}")
            raise

    def get_database_info(self) -> Dict:
        """
        Получает общую информацию о базе данных

        Returns:
            Словарь с информацией о БД
        """
        info = {
            'db_path': self.db_path,
            'db_size': os.path.getsize(self.db_path) if os.path.exists(self.db_path) else 0,
            'tables': self.get_all_tables(),
            'table_counts': {}
        }

        for table in info['tables']:
            try:
                info['table_counts'][table] = self.get_table_row_count(table)
            except:
                info['table_counts'][table] = 0

        self.logger.info("Получена информация о БД")
        return info

    def print_database_info(self):
        """Выводит информацию о базе данных"""
        info = self.get_database_info()

        print("\n" + "="*70)
        print("ИНФОРМАЦИЯ О БАЗЕ ДАННЫХ")
        print("="*70)
        print(f"Путь к БД: {info['db_path']}")
        print(f"Размер БД: {info['db_size'] / 1024:.2f} KB")
        print(f"\nТаблицы в БД: {len(info['tables'])}")
        print("-"*70)
        print(f"{'Таблица':<30} {'Количество строк':<20}")
        print("-"*70)

        for table, count in info['table_counts'].items():
            print(f"{table:<30} {count:<20}")

        print("="*70 + "\n")


def main():
    """
    Основная функция для демонстрации работы DatabaseManager
    """
    print("="*70)
    print("Database Manager - Система управления БД liquidity_data.db")
    print("="*70)

    try:
        # Используем context manager для работы с БД
        with DatabaseManager() as db:
            print("\n[1] Создание всех таблиц...")
            db.create_all_tables()

            print("\n[2] Проверка существования таблиц...")
            table_status = db.check_all_tables()
            for table, exists in table_status.items():
                status = "[OK] Существует" if exists else "[--] Не существует"
                print(f"  {table}: {status}")

            print("\n[3] Информация о базе данных:")
            db.print_database_info()

            print("\n[4] Структуры таблиц:")
            db.print_all_structures()

        print("\n" + "="*70)
        print("Инициализация базы данных завершена успешно!")
        print("="*70)

    except Exception as e:
        print(f"\n[ERROR] Ошибка при работе с БД: {e}")
        raise


if __name__ == "__main__":
    main()
