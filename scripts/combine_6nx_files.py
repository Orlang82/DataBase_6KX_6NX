import sys
import locale

# Настройка кодировки для консоли Windows
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')
    # Альтернативный вариант, если верхний не сработает
    # locale.setpreferredencoding('UTF-8')

import pandas as pd
import os
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional, List


class CombineData6NX:
    """
    Класс для объединения файлов 6NX в один файл Excel
    и создания дополнительного файла NSFR_Combined.xlsx
    """

    def __init__(self, folder_path: Optional[str] = None):
        """
        Инициализация класса

        Args:
            folder_path: Путь к папке с файлами 6NX.
                        Если не указан, используется путь по умолчанию
        """
        if folder_path is None:
            self.folder_path = r'r:\Подразделения\РИСК-менеджмент\Внутренние\3 - РИСК ЛИКВИДНОСТИ\DB_NSFR\6N'
        else:
            self.folder_path = folder_path

        # DataFrame для хранения объединенных данных
        self.combined_df: Optional[pd.DataFrame] = None
        self.nsfr_result_df: Optional[pd.DataFrame] = None

        # Настройка логирования
        self._setup_logging()

        self.logger.info(f"Инициализирован CombineData6NX для папки: {self.folder_path}")

    def _setup_logging(self):
        """Настройка логирования"""
        # Создаем директорию для логов
        log_dir = Path(__file__).parent / 'logs'
        log_dir.mkdir(exist_ok=True)

        log_file = log_dir / f'combine_6nx_{datetime.now().strftime("%Y%m%d")}.log'

        # Создаем логгер
        self.logger = logging.getLogger('CombineData6NX')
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

    def get_6nx_files(self) -> List[str]:
        """Поиск файлов формата 6NX_DDMMYYYY.xlsx"""
        try:
            self.logger.info(f"Поиск файлов 6NX в папке: {self.folder_path}")

            if not os.path.exists(self.folder_path):
                self.logger.error(f"Папка не найдена: {self.folder_path}")
                raise FileNotFoundError(f"Папка не найдена: {self.folder_path}")

            files = []
            for filename in os.listdir(self.folder_path):
                if filename.startswith('6NX_') and filename.endswith('.xlsx'):
                    files.append(filename)

            files.sort()
            self.logger.info(f"Найдено файлов 6NX: {len(files)}")

            return files

        except FileNotFoundError:
            self.logger.error(f"Папка не найдена: {self.folder_path}")
            raise
        except PermissionError as e:
            self.logger.error(f"Нет доступа к папке {self.folder_path}: {e}")
            raise
        except Exception as e:
            self.logger.error(f"Ошибка при чтении папки: {e}")
            raise

    def extract_date_from_filename(self, filename: str) -> Optional[str]:
        """
        Извлекает дату из имени файла и преобразует в формат DD.MM.YYYY

        Args:
            filename: Имя файла в формате 6NX_DDMMYYYY.xlsx

        Returns:
            Дата в формате DD.MM.YYYY или None при ошибке
        """
        try:
            date_part = filename.split('_')[1]
            date_str = date_part.split('.')[0]
            date_obj = datetime.strptime(date_str, '%d%m%Y')
            result = date_obj.strftime('%d.%m.%Y')

            self.logger.debug(f"Дата из файла {filename}: {result}")
            return result

        except IndexError as e:
            self.logger.error(f"Неверный формат имени файла {filename}: {e}")
            return None
        except ValueError as e:
            self.logger.error(f"Неверный формат даты в файле {filename}: {e}")
            return None
        except Exception as e:
            self.logger.error(f"Ошибка при извлечении даты из файла {filename}: {e}")
            return None

    def calculate_cur(self, r030_value: str) -> str:
        """
        Рассчитывает значение CUR на основе R030 (аналогично R031)

        Args:
            r030_value: Код валюты

        Returns:
            'NV' для национальной валюты (980),
            '#' для неопределенных,
            'FCY' для иностранной валюты
        """
        if str(r030_value) == '980':
            return 'NV'
        elif str(r030_value) == '#':
            return '#'
        else:
            return 'FCY'

    def validate_data(self, df: pd.DataFrame, filename: str) -> bool:
        """
        Валидация данных перед обработкой

        Args:
            df: DataFrame для валидации
            filename: Имя файла для логирования

        Returns:
            True если данные валидны, False иначе
        """
        try:
            # Проверка наличия обязательных колонок
            required_columns = ['REC_NO', 'EKP', 'R030', 'S242', 'S320', 'F083A', 'T100']
            missing_columns = [col for col in required_columns if col not in df.columns]

            if missing_columns:
                self.logger.error(f"В файле {filename} отсутствуют колонки: {missing_columns}")
                return False

            # Проверка на пустой DataFrame
            if df.empty:
                self.logger.warning(f"Файл {filename} содержит пустой набор данных")
                return False

            # Проверка на наличие данных в ключевых колонках
            if df['EKP'].isna().all():
                self.logger.error(f"В файле {filename} колонка EKP не содержит данных")
                return False

            self.logger.debug(f"Валидация файла {filename} прошла успешно")
            return True

        except Exception as e:
            self.logger.error(f"Ошибка валидации файла {filename}: {e}")
            return False

    def process_files(self) -> bool:
        """
        Обработка всех файлов 6NX и создание объединенных файлов

        Returns:
            True если обработка прошла успешно, False иначе
        """
        try:
            self.logger.info("="*70)
            self.logger.info("НАЧАЛО ОБРАБОТКИ ФАЙЛОВ 6NX")
            self.logger.info("="*70)

            # Получаем список файлов
            files_list = self.get_6nx_files()

            if not files_list:
                self.logger.error("Файлы формата 6NX_*.xlsx не найдены в указанной папке")
                print("Файлы формата 6NX_*.xlsx не найдены в указанной папке")
                return False

            print(f"Найдено файлов для обработки: {len(files_list)}")

            # Список для хранения данных из всех файлов
            all_dataframes = []

            # Обрабатываем каждый файл
            for filename in files_list:
                try:
                    self.logger.info(f"Обрабатывается файл: {filename}")
                    print(f"Обрабатывается файл: {filename}")

                    file_path = os.path.join(self.folder_path, filename)

                    # Попытка чтения с разными кодировками
                    try:
                        df = pd.read_excel(file_path, skiprows=8, dtype=str)
                    except UnicodeDecodeError:
                        self.logger.warning(f"Проблема с кодировкой в {filename}, пробуем альтернативный метод")
                        df = pd.read_excel(file_path, skiprows=8, dtype=str, engine='openpyxl')

                    # Валидация данных
                    if not self.validate_data(df, filename):
                        self.logger.warning(f"Файл {filename} не прошел валидацию, пропускаем")
                        continue

                    # Извлекаем дату из имени файла
                    file_date = self.extract_date_from_filename(filename)
                    if file_date is None:
                        self.logger.error(f"Не удалось извлечь дату из файла {filename}")
                        print(f"Не удалось извлечь дату из файла {filename}")
                        continue

                    # Обработка данных
                    df['Date'] = file_date
                    df['CUR'] = df['R030'].apply(self.calculate_cur)
                    df = df[['Date', 'REC_NO', 'EKP', 'R030', 'CUR', 'S242', 'S320', 'F083A', 'T100']]
                    all_dataframes.append(df)

                    self.logger.info(f"Файл {filename} успешно обработан. Строк данных: {len(df)}")
                    print(f"Файл {filename} успешно обработан. Строк данных: {len(df)}")

                except FileNotFoundError:
                    self.logger.error(f"Файл не найден: {filename}")
                    print(f"Ошибка: Файл не найден: {filename}")
                    continue
                except PermissionError:
                    self.logger.error(f"Нет доступа к файлу: {filename}")
                    print(f"Ошибка: Нет доступа к файлу: {filename}")
                    continue
                except Exception as e:
                    self.logger.error(f"Ошибка при обработке файла {filename}: {e}", exc_info=True)
                    print(f"Ошибка при обработке файла {filename}: {e}")
                    continue

            if not all_dataframes:
                self.logger.error("Нет данных для объединения")
                print("Нет данных для объединения")
                return False

            # Объединяем все DataFrame в один
            self.logger.info("Объединяем все данные...")
            print("Объединяем все данные...")
            self.combined_df = pd.concat(all_dataframes, ignore_index=True)

            # Сохраняем основной объединенный файл
            output_path_combined = os.path.join(self.folder_path, 'Combined_6NX_Data.xlsx')
            try:
                self.combined_df.to_excel(output_path_combined, index=False, engine='openpyxl')
                self.logger.info(f"Основной файл успешно сохранен: {output_path_combined}")
                self.logger.info(f"Общее количество строк: {len(self.combined_df)}")
                print(f"Основной файл успешно сохранен: {output_path_combined}")
                print(f"Общее количество строк: {len(self.combined_df)}")
            except PermissionError:
                self.logger.error(f"Нет доступа для записи в файл: {output_path_combined}")
                print(f"Ошибка: Нет доступа для записи в файл: {output_path_combined}")
                return False
            except Exception as e:
                self.logger.error(f"Ошибка при сохранении основного файла: {e}", exc_info=True)
                print(f"Ошибка при сохранении основного файла: {e}")
                return False

            # ========== Создание файла NSFR_Combined.xlsx ==========
            self.logger.info("Формируем файл NSFR_Combined.xlsx...")
            print("\nФормируем файл NSFR_Combined.xlsx...")

            # Фильтруем данные для A6N001
            nsfr_data = self.combined_df[self.combined_df['EKP'] == 'A6N001'][['Date', 'T100']].copy()

            self.logger.info(f"Найдено записей A6N001: {len(nsfr_data)}")
            print(f"Найдено записей A6N001: {len(nsfr_data)}")

            # Если есть несколько записей на одну дату для A6N001, берем первую
            nsfr_data = nsfr_data.drop_duplicates(subset=['Date'], keep='first')

            # Создаем итоговый DataFrame для NSFR
            nsfr_result = pd.DataFrame()

            # Добавляем колонку Date
            nsfr_result['Date'] = nsfr_data['Date']

            # Рассчитываем NSFR (T100 для A6N001 деленное на 100)
            nsfr_result['NSFR'] = pd.to_numeric(nsfr_data['T100'], errors='coerce') / 100

            # Добавляем фиксированные значения
            nsfr_result['Min_NRM'] = '100%'
            nsfr_result['Target'] = '110%'

            # Сортируем по дате
            nsfr_result = nsfr_result.sort_values('Date').reset_index(drop=True)

            # Сохраняем результат в атрибут класса
            self.nsfr_result_df = nsfr_result

            # Сохраняем файл NSFR_Combined.xlsx
            output_path_nsfr = os.path.join(self.folder_path, 'NSFR_Combined.xlsx')

            try:
                nsfr_result.to_excel(output_path_nsfr, index=False, engine='openpyxl')
                self.logger.info(f"Файл NSFR_Combined.xlsx успешно сохранен: {output_path_nsfr}")
                self.logger.info(f"Количество строк в NSFR файле: {len(nsfr_result)}")
                print(f"Файл NSFR_Combined.xlsx успешно сохранен: {output_path_nsfr}")
                print(f"Количество строк в NSFR файле: {len(nsfr_result)}")

                # Показываем первые несколько строк NSFR файла для проверки
                print("\nПервые 5 строк NSFR файла:")
                print(nsfr_result.head().to_string(index=False))

            except PermissionError:
                self.logger.error(f"Нет доступа для записи в файл: {output_path_nsfr}")
                print(f"Ошибка: Нет доступа для записи в файл: {output_path_nsfr}")
                return False
            except Exception as e:
                self.logger.error(f"Ошибка при сохранении NSFR файла: {e}", exc_info=True)
                print(f"Ошибка при сохранении NSFR файла: {e}")
                return False

            self.logger.info("="*70)
            self.logger.info("ОБРАБОТКА ФАЙЛОВ 6NX ЗАВЕРШЕНА УСПЕШНО")
            self.logger.info("="*70)

            return True

        except Exception as e:
            self.logger.error(f"Критическая ошибка при обработке файлов: {e}", exc_info=True)
            print(f"Критическая ошибка при обработке файлов: {e}")
            return False

    def get_dataframe(self, data_type: str = 'combined') -> Optional[pd.DataFrame]:
        """
        Возвращает готовый DataFrame

        Args:
            data_type: Тип данных ('combined' для Combined_6NX_Data,
                                   'nsfr' для NSFR_Combined)

        Returns:
            DataFrame или None если данные не готовы
        """
        if data_type == 'combined':
            if self.combined_df is None:
                self.logger.warning("Объединенные данные еще не созданы. Запустите process_files()")
                return None
            return self.combined_df.copy()

        elif data_type == 'nsfr':
            if self.nsfr_result_df is None:
                self.logger.warning("NSFR данные еще не созданы. Запустите process_files()")
                return None
            return self.nsfr_result_df.copy()

        else:
            self.logger.error(f"Неизвестный тип данных: {data_type}")
            return None


def combine_6nx_files_and_generate_nsfr():
    """
    Обертка для обратной совместимости
    Основная функция для объединения файлов 6NX
    """
    processor = CombineData6NX()
    return processor.process_files()

# Запуск основной функции
if __name__ == "__main__":
    combine_6nx_files_and_generate_nsfr()
