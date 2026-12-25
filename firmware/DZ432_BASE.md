# Системная база для DEXP DZ-432

**25 декабря 2026 · этап 2 остаётся открытым.** Проверены исходники Android 12 для H618, драйверы и файлы радиомодуля. Совместимого продукта для сборки VΛRDEN OS под конкретную плату пока нет. В проект не включали чужой образ, модули ядра или прошивки радиочипа.

Целевой экземпляр работает на `DZ-432_TVM1_261013` с ядром `5.4.125+`. На корпусе указан Shenzhen Hustar. [Профиль приставки](../DZ-432.md) содержит только аппаратные характеристики. Сопоставление выполнено по [исходникам SINOVOIP для Banana Pi](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/tree/250eabfc529518b7f26432663ed0a867ab2f625d), версия `250eabfc529518b7f26432663ed0a867ab2f625d`.

## Как различаются платы

В [реестре продуктов Apollo](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/device/softwinner/apollo/AndroidProducts.mk) семь продуктов. Шесть указывают модели Allwinner или Banana Pi. У [apollo_p7](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/device/softwinner/apollo/apollo_p7.mk#L8) поле `PRODUCT_MODEL` пустое. Ни один файл не указывает DZ-432.

В [десяти описаниях плат H618](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/tree/250eabfc529518b7f26432663ed0a867ab2f625d/longan/device/config/chips/h618/configs) семь раз встречается одна и та же пара из диагностики. Это модель `sun50iw9` и список совместимости `allwinner,h616`, `arm,sun50iw9p1`. При этом сами платы по-разному подключают периферию.

| Описание платы | Сигнал пробуждения от Bluetooth | Обнаружение карты памяти |
| --- | --- | --- |
| p1 и [p2](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/device/config/chips/h618/configs/p2/linux-5.4/board.dts#L882) | PG16, высокий уровень | PF6, низкий уровень |
| [p7](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/device/config/chips/h618/configs/p7/linux-5.4/board.dts#L928) | PG16, низкий уровень | PF6, низкий уровень |
| [p7l](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/device/config/chips/h618/configs/p7l/linux-5.4/board.dts#L148) | PG16, высокий уровень | PI16, низкий уровень |
| perf1, perf2, perf3 | Не указан в самом board.dts | Не указано в самом board.dts |

Сравнивались исходные файлы до применения общих описаний, наложений и изменений загрузчика. На DZ-432 подключение этих линий неизвестно. Например, у p2 питание USB указано на PH8, а узел `&sdc2` отключён при наличии настроек загрузки с card2. Переносить эти параметры на eMMC BJTD4R без заводского дерева устройств нельзя.

## Ядро, сеть и мультимедиа

| Что сверено | Что установлено |
| --- | --- |
| [Ядро](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/kernel/linux-5.4/Makefile) и [конфигурация H618](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/kernel/linux-5.4/arch/arm64/configs/sun50iw9p1smp_h618_android_defconfig) | Базовая версия 5.4.125 совпадает. В конфигурации есть Mali-G31 и модули AIC8800. На приставке `r8152` загружен как модуль, в этой конфигурации он встроен (`CONFIG_USB_RTL8152=y`). Фактические настройки сборки ядра DEXP неизвестны. |
| [SDIO при запуске](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/kernel/linux-5.4/drivers/net/wireless/aic8800/aic8800_bsp/aicsdio.c#L37) и [в рабочем режиме](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/kernel/linux-5.4/drivers/net/wireless/aic8800/aic8800_fdrv/aicwf_sdio.c#L363) | Пара `544A:0146` и `5449:0145` соответствует ветке AIC8800D в этом драйвере. В Android [выбор драйвера](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/hardware/aw/wireless/hwinfo/libhwinfo.c#L164) для второго кода ведёт к `aic8800_fdrv`. Ревизию чипа эти два кода не определяют. |
| USB и пульт | В наборе есть исходники контроллеров EHCI/OHCI, USB-сети и HDMI-CEC. Привязка портов, режимы питания и раскладка TVM Remote Keyboard `1D5A:C081` у DEXP остаются неизвестными. [Владелец другой DZ-432](https://4pda.to/forum/index.php?showtopic=1067484&st=1140) сообщил, что с прошивкой для TX68 подключился Wi-Fi, но перестали определяться USB-накопители. |
| Видео, графика и звук | Проверены описания OMX и Codec2, исходники компонентов AVC, HEVC и VP9, аудио H618, HDMI-CEC и сведения о версиях Mali. Для AVC и HEVC в обоих XML указана точка производительности 1920×1080 при 50 кадрах/с. Она не задаёт предел. Воспроизведение 1080p60 на DZ-432 ещё не проверялось. Комплект библиотек GPU и видео DEXP отсутствует. |

### Файлы AIC8800D

[Таблицы рабочего режима](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/kernel/linux-5.4/drivers/net/wireless/aic8800/aic8800_bsp/aic_bsp_8800d.c#L51) и [выбор по версии чипа](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/kernel/linux-5.4/drivers/net/wireless/aic8800/aic8800_bsp/aic_bsp_8800d.c#L272) проверены вместе с файлами из этого же коммита.

| Ревизия в драйвере | Bluetooth | Wi-Fi |
| --- | --- | --- |
| U02 | `fw_adid.bin`, `fw_patch.bin`, `fw_patch_table.bin` | `fmacfw.bin` |
| U03 и U04 | `fw_adid_u03.bin`, `fw_patch_u03.bin`, `fw_patch_table_u03.bin` | `fmacfw.bin` |

Проверены все семь двоичных файлов и `aic_userconfig.txt`. Выбор таблицы зависит от ревизии, которую драйвер читает у самого чипа. Заводские параметры радиомодуля DEXP пока не получены. Режим радиотестов в подбор не входит.

## Что нужно для завершения этапа

В [загрузках DNS](https://www.dns-shop.ru/product/driver/0e70674a5c34b23c/mediapleer-dexp-dz-432/) опубликованы инструкция и сертификат. В [ответе DNS](https://club.dns-shop.ru/discussions/t-136-mediapleeryi/618821-obnovlenie-programmnogo-obespecheniya-mediapleer-dexp-dz-432/) описано обновление по сети. Открытый комплект для сборки именно этой ревизии найти не удалось.

Для сверки нужен заводской пакет под эту плату с данными о версии и происхождении либо исходный комплект производителя для Android 12. Нужно сопоставить DTB/DTBO, питание и память, загрузку, разметку, конфигурацию ядра и модули, системные библиотеки и настройку пульта. Даже полный архив обновления может содержать только готовые разделы. Для сборки по-прежнему нужен совместимый продукт Android с исходниками платформы и необходимыми компонентами производителя.

## Как повторить проверку

[Перечень файлов](h618-reference.tsv) содержит пути, размеры и SHA-256. Утилита сверяет 240 файлов общим размером 4 076 119 байт. Результат в JSON описывает только эту версию исходников. Для готовой копии используют первую команду, для получения той же выборки в новом каталоге вне проекта — вторую.

```bash
python3 tools/review_h618.py --verify "$H618_SOURCE"
python3 tools/review_h618.py --fetch "$NEW_REFERENCE_DIR"
```

Проверка не запускает чужие программы и не подключает файлы к сборке. Семь автономных тестов запускаются командой `python3 tests/review_h618_test.py`. На момент сверки файлы получены через GitHub. Повторная загрузка проверена на сохранённых ответах, без второго обращения к серверу.
