"""
Data Importer для импорта данных из файлов 6KX и 6NX в базу данных SQLite
Использует классы CombineData6KX, CombineData6NX и DatabaseManager
"""

import sys

# Настройка кодировки для консоли Windows
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')

import pandas as pd
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional, Tuple
from tqdm import tqdm

# Импорт классов из других модулов
from combine_6kx_files import CombineData6KX
from combine_6nx_files import CombineData6NX
from db_manager import DatabaseManager


class DataImporter:
    """
    Класс для импорта данных из файлов 6KX и 6NX в базу данных SQLite
    """

    def __init__(self, db_manager: Optional[DatabaseManager] = None):
        """
        Инициализация импортера

        Args:
            db_manager: Экземпляр DatabaseManager. Если не указан, создается новый
        """
        self.db_manager = db_manager
        self._external_db = db_manager is not None

        # Настройка логирования
        self._setup_logging()

        self.logger.info("DataImporter инициализирован")

    def _setup_logging(self):
        """Настройка логирования"""
        log_dir = Path(__file__).parent.parent / 'logs'
        log_dir.mkdir(exist_ok=True)

        log_file = log_dir / f'data_importer_{datetime.now().strftime("%Y%m%d")}.log'

        # Создаем логгер
        self.logger = logging.getLogger('DataImporter')
        self.logger.setLevel(logging.DEBUG)

        # Очищаем существующие handlers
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

    def _validate_dataframe(self, df: pd.DataFrame, required_columns: list,
                           data_type: str) -> bool:
        """
        Валидация DataFrame перед импортом

        Args:
            df: DataFrame для валидации
            required_columns: Список обязательных колонок
            data_type: Тип данных (для логирования)

        Returns:
            True если валидация успешна, False иначе
        """
        try:
            # Проверка на None или пустой DataFrame
            if df is None or df.empty:
                self.logger.error(f"DataFrame для {data_type} пуст или None")
                return False

            # Проверка наличия обязательных колонок
            missing_columns = [col for col in required_columns if col not in df.columns]
            if missing_columns:
                self.logger.error(f"В DataFrame {data_type} отсутствуют колонки: {missing_columns}")
                return False

            # Проверка на наличие данных
            if len(df) == 0:
                self.logger.warning(f"DataFrame {data_type} не содержит данных")
                return False

            self.logger.debug(f"Валидация DataFrame {data_type} прошла успешно. Строк: {len(df)}")
            return True

        except Exception as e:
            self.logger.error(f"Ошибка при валидации DataFrame {data_type}: {e}")
            return False

    def _check_duplicates_by_date(self, df: pd.DataFrame, date_column: str = 'Date') -> int:
        """
        Проверяет и логирует дубликаты по дате

        Args:
            df: DataFrame для проверки
            date_column: Название колонки с датой

        Returns:
            Количество дубликатов
        """
        try:
            duplicates = df[df.duplicated(subset=[date_column], keep=False)]
            duplicate_count = len(duplicates)

            if duplicate_count > 0:
                unique_dates = duplicates[date_column].unique()
                self.logger.warning(f"Найдено {duplicate_count} дубликатов по дате")
                self.logger.debug(f"Даты с дубликатами: {unique_dates}")

            return duplicate_count

        except Exception as e:
            self.logger.error(f"Ошибка при проверке дубликатов: {e}")
            return 0

    def _check_duplicates_by_composite_key(self, df: pd.DataFrame,
                                          key_columns: list) -> int:
        """
        Проверяет и логирует дубликаты по составному ключу

        Args:
            df: DataFrame для проверки
            key_columns: Список колонок составного ключа

        Returns:
            Количество дубликатов
        """
        try:
            duplicates = df[df.duplicated(subset=key_columns, keep=False)]
            duplicate_count = len(duplicates)

            if duplicate_count > 0:
                self.logger.warning(f"Найдено {duplicate_count} дубликатов по ключу {key_columns}")
                self.logger.debug(f"Первые дубликаты:\n{duplicates.head()}")

            return duplicate_count

        except Exception as e:
            self.logger.error(f"Ошибка при проверке дубликатов: {e}")
            return 0

    def import_6kx_data(self, folder_path: Optional[str] = None,
                       batch_size: int = 1000) -> Dict[str, int]:
        """
        Импортирует данные 6KX в базу данных

        Args:
            folder_path: Путь к папке с файлами 6KX (опционально)
            batch_size: Размер пакета для вставки (по умолчанию 1000)

        Returns:
            Словарь с результатами импорта:
            {
                'combined': количество импортированных записей Combined_6KX,
                'lcr': количество импортированных записей LCR_Combined,
                'success': True/False
            }
        """
        result = {'combined': 0, 'lcr': 0, 'success': False}

        try:
            self.logger.info("="*70)
            self.logger.info("НАЧАЛО ИМПОРТА ДАННЫХ 6KX")
            self.logger.info("="*70)

            # Создаем процессор для файлов 6KX
            print("\n[1] Обработка файлов 6KX...")
            processor = CombineData6KX(folder_path)

            # Обрабатываем файлы
            if not processor.process_files():
                self.logger.error("Ошибка при обработке файлов 6KX")
                return result

            # Получаем DataFrame'ы
            print("\n[2] Получение данных для импорта...")
            combined_df = processor.get_dataframe('combined')
            lcr_df = processor.get_dataframe('lcr')

            # Валидация данных Combined_6KX
            if not self._validate_dataframe(
                combined_df,
                ['Date', 'REC_NO', 'EKP', 'R030', 'R031', 'T100'],
                'Combined_6KX'
            ):
                self.logger.error("Валидация Combined_6KX не прошла")
                return result

            # Валидация данных LCR_Combined
            if not self._validate_dataframe(
                lcr_df,
                ['Date', 'LCRвв', 'LCRів', 'Min_NRM', 'Target'],
                'LCR_Combined'
            ):
                self.logger.error("Валидация LCR_Combined не прошла")
                return result

            # Проверяем дубликаты
            print("\n[3] Проверка дубликатов...")
            self._check_duplicates_by_date(combined_df, 'Date')
            self._check_duplicates_by_date(lcr_df, 'Date')

            # Импортируем данные в БД
            print("\n[4] Импорт данных в базу данных...")

            # Используем существующий или создаем новый DatabaseManager
            if self._external_db:
                db = self.db_manager
                self.logger.info("Используется внешний DatabaseManager")
            else:
                db = DatabaseManager()
                db.__enter__()
                self.logger.info("Создан новый DatabaseManager")

            try:
                # Создаем таблицы если их нет
                db.create_table_db_6kx()
                db.create_table_lcr_combined()

                # === ИМПОРТ Combined_6KX ===
                print(f"\n  Импорт Combined_6KX ({len(combined_df)} записей)...")
                self.logger.info(f"Начало импорта Combined_6KX: {len(combined_df)} записей")

                # Подготавливаем данные для вставки
                # Преобразуем Min_NRM и Target из строк в числа (убираем %)
                combined_records = []
                for _, row in tqdm(combined_df.iterrows(),
                                  total=len(combined_df),
                                  desc="  Подготовка данных Combined_6KX"):
                    try:
                        # Преобразуем T100 в float
                        t100_value = float(row['T100']) if pd.notna(row['T100']) else None

                        combined_records.append((
                            row['Date'],
                            int(row['REC_NO']) if pd.notna(row['REC_NO']) else None,
                            row['EKP'],
                            row['R030'],
                            row['R031'],
                            t100_value
                        ))
                    except Exception as e:
                        self.logger.warning(f"Ошибка при обработке строки Combined_6KX: {e}")
                        continue

                # Вставка данных пакетами
                insert_sql = """
                    INSERT OR REPLACE INTO DB_6KX
                    (Date, REC_NO, EKP, R030, R031, T100)
                    VALUES (?, ?, ?, ?, ?, ?)
                """

                inserted_count = 0
                for i in tqdm(range(0, len(combined_records), batch_size),
                             desc="  Вставка данных Combined_6KX"):
                    batch = combined_records[i:i + batch_size]
                    db.cursor.executemany(insert_sql, batch)
                    inserted_count += len(batch)

                result['combined'] = inserted_count
                self.logger.info(f"Импортировано записей Combined_6KX: {inserted_count}")
                print(f"  ✓ Импортировано записей: {inserted_count}")

                # === ИМПОРТ LCR_Combined ===
                print(f"\n  Импорт LCR_Combined ({len(lcr_df)} записей)...")
                self.logger.info(f"Начало импорта LCR_Combined: {len(lcr_df)} записей")

                # Подготавливаем данные для вставки
                lcr_records = []
                for _, row in tqdm(lcr_df.iterrows(),
                                  total=len(lcr_df),
                                  desc="  Подготовка данных LCR"):
                    try:
                        # Преобразуем проценты в числа
                        min_nrm = float(row['Min_NRM'].replace('%', '')) if isinstance(row['Min_NRM'], str) else float(row['Min_NRM'])
                        target = float(row['Target'].replace('%', '')) if isinstance(row['Target'], str) else float(row['Target'])

                        lcr_records.append((
                            row['Date'],
                            float(row['LCRвв']) if pd.notna(row['LCRвв']) else None,
                            float(row['LCRів']) if pd.notna(row['LCRів']) else None,
                            min_nrm,
                            target
                        ))
                    except Exception as e:
                        self.logger.warning(f"Ошибка при обработке строки LCR: {e}")
                        continue

                # Вставка данных пакетами
                insert_sql_lcr = """
                    INSERT OR REPLACE INTO LCR_Combined
                    (Date, LCRвв, LCRів, Min_NRM, Target)
                    VALUES (?, ?, ?, ?, ?)
                """

                inserted_lcr_count = 0
                for i in tqdm(range(0, len(lcr_records), batch_size),
                             desc="  Вставка данных LCR"):
                    batch = lcr_records[i:i + batch_size]
                    db.cursor.executemany(insert_sql_lcr, batch)
                    inserted_lcr_count += len(batch)

                result['lcr'] = inserted_lcr_count
                self.logger.info(f"Импортировано записей LCR_Combined: {inserted_lcr_count}")
                print(f"  ✓ Импортировано записей: {inserted_lcr_count}")

                # Фиксируем транзакцию если используем внутренний db_manager
                if not self._external_db:
                    db.conn.commit()
                    self.logger.info("Транзакция 6KX зафиксирована (commit)")

                result['success'] = True

            except Exception as e:
                self.logger.error(f"Ошибка при импорте данных 6KX: {e}", exc_info=True)
                if not self._external_db and db.conn:
                    db.conn.rollback()
                    self.logger.info("Транзакция откачена (rollback)")
                raise

            finally:
                # Закрываем соединение только если создали его сами
                if not self._external_db:
                    db.__exit__(None, None, None)

            self.logger.info("="*70)
            self.logger.info("ИМПОРТ ДАННЫХ 6KX ЗАВЕРШЕН УСПЕШНО")
            self.logger.info("="*70)

            return result

        except Exception as e:
            self.logger.error(f"Критическая ошибка при импорте 6KX: {e}", exc_info=True)
            print(f"\n[ERROR] Критическая ошибка при импорте 6KX: {e}")
            return result

    def import_6nx_data(self, folder_path: Optional[str] = None,
                       batch_size: int = 1000) -> Dict[str, int]:
        """
        Импортирует данные 6NX в базу данных

        Args:
            folder_path: Путь к папке с файлами 6NX (опционально)
            batch_size: Размер пакета для вставки (по умолчанию 1000)

        Returns:
            Словарь с результатами импорта:
            {
                'combined': количество импортированных записей Combined_6NX,
                'nsfr': количество импортированных записей NSFR_Combined,
                'success': True/False
            }
        """
        result = {'combined': 0, 'nsfr': 0, 'success': False}

        try:
            self.logger.info("="*70)
            self.logger.info("НАЧАЛО ИМПОРТА ДАННЫХ 6NX")
            self.logger.info("="*70)

            # Создаем процессор для файлов 6NX
            print("\n[1] Обработка файлов 6NX...")
            processor = CombineData6NX(folder_path)

            # Обрабатываем файлы
            if not processor.process_files():
                self.logger.error("Ошибка при обработке файлов 6NX")
                return result

            # Получаем DataFrame'ы
            print("\n[2] Получение данных для импорта...")
            combined_df = processor.get_dataframe('combined')
            nsfr_df = processor.get_dataframe('nsfr')

            # Валидация данных Combined_6NX
            if not self._validate_dataframe(
                combined_df,
                ['Date', 'REC_NO', 'EKP', 'R030', 'CUR', 'S242', 'S320', 'F083A', 'T100'],
                'Combined_6NX'
            ):
                self.logger.error("Валидация Combined_6NX не прошла")
                return result

            # Валидация данных NSFR_Combined
            if not self._validate_dataframe(
                nsfr_df,
                ['Date', 'NSFR', 'Min_NRM', 'Target'],
                'NSFR_Combined'
            ):
                self.logger.error("Валидация NSFR_Combined не прошла")
                return result

            # Проверяем дубликаты
            print("\n[3] Проверка дубликатов...")
            self._check_duplicates_by_composite_key(combined_df, ['Date', 'REC_NO'])
            self._check_duplicates_by_date(nsfr_df, 'Date')

            # Импортируем данные в БД
            print("\n[4] Импорт данных в базу данных...")

            # Используем существующий или создаем новый DatabaseManager
            if self._external_db:
                db = self.db_manager
                self.logger.info("Используется внешний DatabaseManager")
            else:
                db = DatabaseManager()
                db.__enter__()
                self.logger.info("Создан новый DatabaseManager")

            try:
                # Создаем таблицы если их нет
                db.create_table_db_6nx()
                db.create_table_nsfr_combined()

                # === ИМПОРТ Combined_6NX ===
                print(f"\n  Импорт Combined_6NX ({len(combined_df)} записей)...")
                self.logger.info(f"Начало импорта Combined_6NX: {len(combined_df)} записей")

                # Подготавливаем данные для вставки
                combined_records = []
                for _, row in tqdm(combined_df.iterrows(),
                                  total=len(combined_df),
                                  desc="  Подготовка данных Combined_6NX"):
                    try:
                        # Преобразуем T100 в float
                        t100_value = float(row['T100']) if pd.notna(row['T100']) else None

                        combined_records.append((
                            row['Date'],
                            int(row['REC_NO']) if pd.notna(row['REC_NO']) else None,
                            row['EKP'],
                            row['R030'],
                            row['CUR'],
                            row['S242'],
                            row['S320'],
                            row['F083A'],
                            t100_value
                        ))
                    except Exception as e:
                        self.logger.warning(f"Ошибка при обработке строки Combined_6NX: {e}")
                        continue

                # Вставка данных пакетами
                insert_sql = """
                    INSERT OR REPLACE INTO DB_6NX
                    (Date, REC_NO, EKP, R030, CUR, S242, S320, F083A, T100)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """

                inserted_count = 0
                for i in tqdm(range(0, len(combined_records), batch_size),
                             desc="  Вставка данных Combined_6NX"):
                    batch = combined_records[i:i + batch_size]
                    db.cursor.executemany(insert_sql, batch)
                    inserted_count += len(batch)

                result['combined'] = inserted_count
                self.logger.info(f"Импортировано записей Combined_6NX: {inserted_count}")
                print(f"  ✓ Импортировано записей: {inserted_count}")

                # === ИМПОРТ NSFR_Combined ===
                print(f"\n  Импорт NSFR_Combined ({len(nsfr_df)} записей)...")
                self.logger.info(f"Начало импорта NSFR_Combined: {len(nsfr_df)} записей")

                # Подготавливаем данные для вставки
                nsfr_records = []
                for _, row in tqdm(nsfr_df.iterrows(),
                                  total=len(nsfr_df),
                                  desc="  Подготовка данных NSFR"):
                    try:
                        # Преобразуем проценты в числа
                        min_nrm = float(row['Min_NRM'].replace('%', '')) if isinstance(row['Min_NRM'], str) else float(row['Min_NRM'])
                        target = float(row['Target'].replace('%', '')) if isinstance(row['Target'], str) else float(row['Target'])

                        nsfr_records.append((
                            row['Date'],
                            float(row['NSFR']) if pd.notna(row['NSFR']) else None,
                            min_nrm,
                            target
                        ))
                    except Exception as e:
                        self.logger.warning(f"Ошибка при обработке строки NSFR: {e}")
                        continue

                # Вставка данных пакетами
                insert_sql_nsfr = """
                    INSERT OR REPLACE INTO NSFR_Combined
                    (Date, NSFR, Min_NRM, Target)
                    VALUES (?, ?, ?, ?)
                """

                inserted_nsfr_count = 0
                for i in tqdm(range(0, len(nsfr_records), batch_size),
                             desc="  Вставка данных NSFR"):
                    batch = nsfr_records[i:i + batch_size]
                    db.cursor.executemany(insert_sql_nsfr, batch)
                    inserted_nsfr_count += len(batch)

                result['nsfr'] = inserted_nsfr_count
                self.logger.info(f"Импортировано записей NSFR_Combined: {inserted_nsfr_count}")
                print(f"  ✓ Импортировано записей: {inserted_nsfr_count}")

                # Фиксируем транзакцию если используем внутренний db_manager
                if not self._external_db:
                    db.conn.commit()
                    self.logger.info("Транзакция 6NX зафиксирована (commit)")

                result['success'] = True

            except Exception as e:
                self.logger.error(f"Ошибка при импорте данных 6NX: {e}", exc_info=True)
                if not self._external_db and db.conn:
                    db.conn.rollback()
                    self.logger.info("Транзакция откачена (rollback)")
                raise

            finally:
                # Закрываем соединение только если создали его сами
                if not self._external_db:
                    db.__exit__(None, None, None)

            self.logger.info("="*70)
            self.logger.info("ИМПОРТ ДАННЫХ 6NX ЗАВЕРШЕН УСПЕШНО")
            self.logger.info("="*70)

            return result

        except Exception as e:
            self.logger.error(f"Критическая ошибка при импорте 6NX: {e}", exc_info=True)
            print(f"\n[ERROR] Критическая ошибка при импорте 6NX: {e}")
            return result

    def import_all_data(self, folder_path_6kx: Optional[str] = None,
                       folder_path_6nx: Optional[str] = None,
                       batch_size: int = 1000) -> Dict[str, any]:
        """
        Последовательно импортирует все данные (6KX и 6NX) в одной транзакции

        Args:
            folder_path_6kx: Путь к папке с файлами 6KX (опционально)
            folder_path_6nx: Путь к папке с файлами 6NX (опционально)
            batch_size: Размер пакета для вставки

        Returns:
            Детальный отчет об импорте
        """
        start_time = datetime.now()

        report = {
            'start_time': start_time.strftime('%Y-%m-%d %H:%M:%S'),
            'end_time': None,
            'duration': None,
            'success': False,
            '6kx_result': {},
            '6nx_result': {},
            'total_records': 0,
            'errors': []
        }

        try:
            self.logger.info("="*70)
            self.logger.info("НАЧАЛО ПОЛНОГО ИМПОРТА ДАННЫХ (6KX + 6NX)")
            self.logger.info("="*70)

            print("\n" + "="*70)
            print("ПОЛНЫЙ ИМПОРТ ДАННЫХ В БАЗУ")
            print("="*70)

            # Создаем единый DatabaseManager для всех операций
            with DatabaseManager() as db:
                self.logger.info("Единое соединение с БД установлено")

                # Создаем все таблицы
                print("\n[0] Создание таблиц в базе данных...")
                db.create_all_tables()

                # Используем один экземпляр DataImporter для обоих импортов
                # Передаем DatabaseManager для использования единой транзакции
                importer = DataImporter(db_manager=db)

                # === ИМПОРТ 6KX ===
                print("\n" + "="*70)
                print("ИМПОРТ ДАННЫХ 6KX")
                print("="*70)

                try:
                    kx_result = importer.import_6kx_data(
                        folder_path=folder_path_6kx,
                        batch_size=batch_size
                    )
                    report['6kx_result'] = kx_result

                    if not kx_result['success']:
                        report['errors'].append('Ошибка при импорте данных 6KX')
                        self.logger.error("Импорт 6KX не выполнен")
                    else:
                        report['total_records'] += kx_result['combined'] + kx_result['lcr']

                except Exception as e:
                    error_msg = f"Критическая ошибка при импорте 6KX: {e}"
                    report['errors'].append(error_msg)
                    self.logger.error(error_msg, exc_info=True)
                    raise

                # === ИМПОРТ 6NX ===
                print("\n" + "="*70)
                print("ИМПОРТ ДАННЫХ 6NX")
                print("="*70)

                try:
                    nx_result = importer.import_6nx_data(
                        folder_path=folder_path_6nx,
                        batch_size=batch_size
                    )
                    report['6nx_result'] = nx_result

                    if not nx_result['success']:
                        report['errors'].append('Ошибка при импорте данных 6NX')
                        self.logger.error("Импорт 6NX не выполнен")
                    else:
                        report['total_records'] += nx_result['combined'] + nx_result['nsfr']

                except Exception as e:
                    error_msg = f"Критическая ошибка при импорте 6NX: {e}"
                    report['errors'].append(error_msg)
                    self.logger.error(error_msg, exc_info=True)
                    raise

                # Проверяем общий успех
                report['success'] = (
                    report['6kx_result'].get('success', False) and
                    report['6nx_result'].get('success', False)
                )

            # Вычисляем длительность
            end_time = datetime.now()
            duration = end_time - start_time
            report['end_time'] = end_time.strftime('%Y-%m-%d %H:%M:%S')
            report['duration'] = str(duration)

            # Печатаем итоговый отчет
            self._print_import_report(report)

            self.logger.info("="*70)
            self.logger.info("ПОЛНЫЙ ИМПОРТ ДАННЫХ ЗАВЕРШЕН")
            self.logger.info("="*70)

            return report

        except Exception as e:
            end_time = datetime.now()
            duration = end_time - start_time
            report['end_time'] = end_time.strftime('%Y-%m-%d %H:%M:%S')
            report['duration'] = str(duration)
            report['success'] = False

            error_msg = f"Критическая ошибка при полном импорте: {e}"
            report['errors'].append(error_msg)
            self.logger.error(error_msg, exc_info=True)

            print(f"\n[ERROR] {error_msg}")
            self._print_import_report(report)

            return report

    def _print_import_report(self, report: Dict):
        """
        Выводит детальный отчет об импорте

        Args:
            report: Словарь с результатами импорта
        """
        print("\n" + "="*70)
        print("ОТЧЕТ ОБ ИМПОРТЕ ДАННЫХ")
        print("="*70)
        print(f"Начало:           {report['start_time']}")
        print(f"Окончание:        {report['end_time']}")
        print(f"Длительность:     {report['duration']}")
        print(f"Статус:           {'✓ УСПЕШНО' if report['success'] else '✗ ОШИБКА'}")
        print("-"*70)

        # 6KX результаты
        if report['6kx_result']:
            print("\n6KX ДАННЫЕ:")
            print(f"  Combined_6KX:   {report['6kx_result'].get('combined', 0)} записей")
            print(f"  LCR_Combined:   {report['6kx_result'].get('lcr', 0)} записей")
            print(f"  Статус:         {'✓ Успешно' if report['6kx_result'].get('success') else '✗ Ошибка'}")

        # 6NX результаты
        if report['6nx_result']:
            print("\n6NX ДАННЫЕ:")
            print(f"  Combined_6NX:   {report['6nx_result'].get('combined', 0)} записей")
            print(f"  NSFR_Combined:  {report['6nx_result'].get('nsfr', 0)} записей")
            print(f"  Статус:         {'✓ Успешно' if report['6nx_result'].get('success') else '✗ Ошибка'}")

        print("-"*70)
        print(f"ВСЕГО ИМПОРТИРОВАНО: {report['total_records']} записей")

        # Ошибки
        if report['errors']:
            print("\nОШИБКИ:")
            for error in report['errors']:
                print(f"  ✗ {error}")

        print("="*70 + "\n")


def main():
    """
    Основная функция для демонстрации работы DataImporter
    """
    print("="*70)
    print("Data Importer - Система импорта данных ликвидности")
    print("="*70)

    try:
        # Создаем импортер
        importer = DataImporter()

        # Выполняем полный импорт всех данных
        report = importer.import_all_data()

        # Проверяем результат
        if report['success']:
            print("\n✓ Импорт данных завершен успешно!")

            # Показываем информацию о БД
            print("\nИнформация о базе данных после импорта:")
            with DatabaseManager() as db:
                db.print_database_info()
        else:
            print("\n✗ Импорт данных завершен с ошибками!")
            print("Проверьте логи для получения детальной информации")

    except Exception as e:
        print(f"\n[ERROR] Критическая ошибка: {e}")
        raise


if __name__ == "__main__":
    main()
