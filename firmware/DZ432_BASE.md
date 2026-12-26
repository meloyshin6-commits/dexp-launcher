# Системная база для DEXP DZ-432

**26 декабря 2026 · этап 2 открыт.** На самой плате рядом с USB1 указано **`JH-H618-DZ-432-B4-V1.0`**, ниже `20250825`. Для платы с этой маркировкой и штатной системы `DZ-432_TVM1_261013` подтверждённого комплекта Android 12 пока нет. [Сверка с TX68 и разметкой Apollo](#сверка-с-tx68-и-разметкой-apollo) выявила различия в питании и разметке.

Целевой экземпляр работает на `DZ-432_TVM1_261013` с ядром `5.4.125+`. На корпусе указан Shenzhen Hustar. [Профиль приставки](../DZ-432.md) содержит маркировки и результаты диагностики. Сопоставление выполнено по [исходникам SINOVOIP для Banana Pi](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/tree/250eabfc529518b7f26432663ed0a867ab2f625d), версия `250eabfc529518b7f26432663ed0a867ab2f625d`.

## Признаки штатной сборки B4

В проекте B4 — сокращение от полной маркировки `JH-H618-DZ-432-B4-V1.0`. Отдельной расшифровки кода `B4` от производителя нет. При подборе комплекта нужно сверять маркировку целиком, включая `V1.0`.

Данные одной приставки взяты из сохранённой сводки VΛRDEN Diagnostics 1.1 от 23 декабря и сопоставлены с маркировкой платы от 26 декабря. Заводское происхождение стороннего комплекта пока не установлено.

| Что можно сверить | Показание на DZ-432 | Как применяется |
| --- | --- | --- |
| Отображаемая версия | `DZ-432_TVM1_261013` | `ro.build.display.id` |
| Номер сборки | `20261013.111725` | `ro.build.version.incremental` |
| Система и дата исправлений по данным Android | `12`, `2022-02-05` | `ro.build.version.release` и `ro.build.version.security_patch` |
| Build fingerprint | Номер внутри строки — `20261013.111725` | Сверяется полная строка `Build.FINGERPRINT` |
| Vendor fingerprint | Номер внутри строки — `server10131117` | Сверяется полная строка `ro.vendor.build.fingerprint` |
| Ядро | `5.4.125+ #1 Thu Apr 2 16:42:57 CST 2026` | С релизом в `vermagic` сравнивается только `5.4.125+` |

В обеих строках встречается `google/raven/raven`. Такая метка не меняет идентификацию платы по фото. Переставлять строки местами или требовать их равенства нельзя. [Android 12](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/frameworks/base/core/java/android/os/Build.java#L1156-L1169) может составить `Build.FINGERPRINT` из восьми свойств. [Сверка](../tools/stock_dz432.py) повторяет это только при наличии всех восьми полей в одном файле. Значение `ro.system.build.fingerprint` отдельно не записано. В отчёт не копируются значения из проверяемых файлов.

Значение `stock_label_pair=labels_match` означает совпадение меток этой версии. Оно не доказывает происхождение образов, их целостность или поддержку B4. Различие версий может означать другую сборку для той же модели. Для выбора основы нужно подтверждение от изготовителя, а также сверка компонентов с конкретной платой. При повторной проверке [DNS РФ](https://www.dns-shop.ru/product/driver/0e70674a5c34b23c/mediapleer-dexp-dz-432/) и [DNS Казахстан](https://www.dns-shop.kz/product/driver/0e70674a5c34b23c/mediapleer-dexp-dz-432/) доступны только инструкции и сертификат. Архивы из [обсуждения Tanix, сообщение 1176](https://4pda.to/forum/index.php?showtopic=1067484&st=1160) выложены в ответ на запрос для 6521QF с Android 14. Принадлежность к B4 не подтверждена.

### Диагностика 2.0 на приставке

На двух фотографиях от 26 декабря совпадают с прежней сводкой версия `DZ-432_TVM1_261013`, номер `20261013.111725` и релиз ядра `5.4.125+`. Пустое поле Vendor не позволяет повторно сверить его номер. Чтение `system/build.prop` и `vendor/build.prop` не дало данных. В проверенных свойствах адрес сервера обновлений не найден. Из этого нельзя заключить, что разделы или служба обновлений отсутствуют.

| Проверка | Результат и ограничения |
| --- | --- |
| Радио | `aic:aic8800:0x1:0x54490145`, Wi-Fi `aic / aicwf_sdio`. Снова видны `5449:0145` с `aicwf_sdio` и `544A:0146` с `aicbsp_sdio`. Обозначение семейства AIC8800 согласуется с таблицей Apollo. Точную ревизию чипа эти поля не определяют |
| Bluetooth | В конфигурации включена поддержка AIC, читаются `hwinfo.conf` и `libbt-aic.so`. Сопряжение и выход из сна не проверяли |
| Файлы AIC | В одном каталоге прочитано 8 из 8 файлов. По имени и полному SHA-256 совпали 2 с Apollo и 3 с Radxa. У самих образцов есть два одинаковых файла с совпадающими именами (`fw_adid.bin`, `fw_adid_u03.bin`). Счётчики независимы. Версия 2.1 уточнила результат по каждому имени ниже |
| Модули | Прочитаны файлы `aic8800_bsp.ko`, `aic8800_fdrv.ko`, `aic8800_btlpm.ko` и `mali_kbase.ko`. Среди извлечённых релизов только `5.4.125+`. На этом экране не видно, из каких именно файлов извлечён релиз и какие модули загружены |
| Видео | Начало SHA-256 файла `vendor/etc/media_codecs.xml` — `ebcf2734175e`. У Apollo — `92db5dab000c`. Файлы побайтно различаются, хотя пять имён аппаратных декодеров, показанных версией 1.1, встречаются и у Apollo. Влияние различий на воспроизведение не установлено |
| Пульт | В проверенных каталогах доступна общая `Generic.kl`. Установить активную раскладку TVM по этому экрану нельзя |

[Логика проверок](../diagnostics/Inventory.java) раздельно учитывает доступные файлы и копии для экспорта. В памяти подготовлено 20 файлов плюс отчёт и список проверок. Содержимое архива проверили после перехода на [версию 2.1](#проверка-архива-с-приставки). Экспорт не содержит полного образа прошивки.

### Диагностика 2.1 на приставке

На фото экрана «Сверка драйверов» для `DZ-432_TVM1_261013` видны первые 12 символов SHA-256. Столбец совпадений передаёт результат проверки полного SHA-256 внутри приложения. Префиксы с фотографии сверены с [эталонами](../diagnostics/Reference.java). Позже удалось повторить сравнение по самим файлам из ZIP.

| Файл AIC | Начало SHA-256 | Совпадение |
| --- | --- | --- |
| `aic_userconfig.txt` | `d90dd36fb8a9` | Только Radxa |
| `fmacfw.bin` | `46a6c235a9b1` | Нет |
| `fw_adid.bin` | `1a54cd5f5655` | Apollo и Radxa |
| `fw_adid_u03.bin` | `6c7cc9d899d2` | Apollo и Radxa |
| `fw_patch.bin` | `24456f270a3e` | Нет |
| `fw_patch_table.bin` | `5dd8e3a1d9db` | Нет |
| `fw_patch_table_u03.bin` | `476f59daf7bb` | Нет |
| `fw_patch_u03.bin` | `6128e83c93af` | Нет |

Два совпадения с Apollo входят в три совпадения с Radxa. Пять из восьми файлов отличаются от обоих наборов. По этим данным нельзя определить, какая таблица загружается радиомодулем, или объяснить зависания.

Для каждого из `aic8800_bsp.ko`, `aic8800_fdrv.ko`, `aic8800_btlpm.ko` и `mali_kbase.ko` отдельно показан `5.4.125+`. Это совпадает с релизом работающего ядра. Возможность загрузки в другое ядро и совместимость по символам остаются открытыми.

### Проверка архива с приставки

Для `DZ-432_TVM1_261013 / 20261013.111725` проверены все 22 записи ZIP из Диагностики 2.1. По `SHA256.txt` совпали 19 полных копий и отфильтрованный `hwinfo.conf`. Остальные две записи ZIP — отчёт и сам список. У десяти библиотек есть только хеши. Эти данные позволяют сравнить будущий комплект с содержимым одной работающей приставки. Происхождение заводской прошивки ими не подтверждается.

| Компонент | Проверено по файлам | Что ещё требуется |
| --- | --- | --- |
| Wi-Fi и Bluetooth | В `/proc/modules` отчёта есть `aic8800_bsp`, `aic8800_fdrv` и `aic8800_btlpm`. В FDRV 6.4.3.0 явно объявлен `5449:0145`. У BSP маска `sdio:c07v*d*` без точного ID. Обе зависимости FDRV и BTLPM указывают на BSP | BSP требует `sunxi_rfkill`. Файл есть в списке `modules.load`, но версия 2.1 не запрашивала его. В отфильтрованном `hwinfo.conf` только секция `dummy`. Поддержку AIC определяли отдельно. Сопряжение и сон не проверены |
| AIC | Восемь файлов из одного каталога сравнили побайтно с двумя образцами. Таблица выше подтверждена. В частности, `fmacfw.bin` отличается от обоих | Сохранить родной комплект целиком. Активную ревизию патча по содержимому каталога выбрать нельзя |
| Графика | `mali_kbase.ko` сообщает `r20p0-01rel0 (UK version 11.17)`. Есть хеши GLES, hwcomposer и gralloc | Сверить библиотеки с кандидатом и проверить фактическую частоту отрисовки |
| USB | `ehci-sunxi` и `ohci-sunxi` зависят от `sunxi-hci`. Все три файла есть | Наличие файлов не подтверждает работу контроллеров на другой системе |
| Пульт | В `system/usr/keylayout/Generic.kl` есть `key 106 DPAD_RIGHT`, что согласуется с полученным событием | Нет подтверждения выбора именно этой раскладки. Специальная раскладка TVM не попала в архив |

**Согласованность модулей.** Семь файлов AArch64 имеют одинаковый `vermagic` — `5.4.125+ SMP preempt mod_unload modversions aarch64`. В секциях `__versions` найдено 815 записей для 505 разных символов. У 185 символов, встречающихся в нескольких модулях, нет расхождений CRC. Сверка относится только к этим модулям между собой. Для следующей проверки нужны [версии экспортированных символов](https://docs.kernel.org/kbuild/modules.html#module-versioning) ядра и зависимостей конкретного кандидата, например из соответствующего `Module.symvers`.

**Видео.** Файл `media_codecs_performance.xml` побайтно совпал с Apollo. В основном XML у DEXP дополнительно объявлены декодеры Allwinner `avc.secure`, `hevc.secure` и `vp9.secure` с обязательным `secure-playback`. Пять обычных объявлений из отчёта совпали с Apollo по именам, типам и ограничениям. Заменять основной XML образцом Apollo нельзя без отдельной проверки защищённого видео. Сами записи не подтверждают работу DRM в Wink. Включаемые `media_codecs_google_audio.xml` и `media_codecs_google_video.xml` в экспорт не попали.

Для AVC и HEVC указан [показатель производительности](https://developer.android.com/reference/android/media/MediaCodecInfo.VideoCapabilities.PerformancePoint) 1920 × 1080 при 50 кадрах/с. В общей записи VP9 предел битрейта 2 Мбит/с, в защищённой 20 Мбит/с. Это данные XML. Частоту HDMI, пропуски кадров меню и выбор декодера проигрывателем нужно измерять отдельно.

**Повторение проверки.** Запустить `python3 tools/review_vendor.py /path/to/Varden-Diagnostics-2.1.zip` локально. Поле `diagnostics_integrity` показывает число проверенных копий и распределение записей по типу. Версия 2.1 использует заголовок списка `VARDEN 2.0`. Для каждого каталога `module_symbol_crcs` отдельно считает совпадения по именам и конфликты CRC. Сравниваются только распознанные таблицы AArch64, количество участников указано в `modules_with_versions`. Архив и файлы устройства остаются вне репозитория.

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
| [Ядро](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/kernel/linux-5.4/Makefile) и [конфигурация H618](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/kernel/linux-5.4/arch/arm64/configs/sun50iw9p1smp_h618_android_defconfig) | Базовая версия 5.4.125 совпадает. В конфигурации есть Mali-G31 и модули AIC8800. В этой конфигурации `CONFIG_USB_RTL8152=y`. [Диагностика B4](#сверка-драйверов-с-показаниями-b4) не позволяет установить, как подключён `r8152`. Фактические настройки сборки ядра DEXP неизвестны. |
| [SDIO при запуске](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/kernel/linux-5.4/drivers/net/wireless/aic8800/aic8800_bsp/aicsdio.c#L37) и [в рабочем режиме](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/kernel/linux-5.4/drivers/net/wireless/aic8800/aic8800_fdrv/aicwf_sdio.c#L363) | Пара `544A:0146` и `5449:0145` соответствует ветке AIC8800D в этом драйвере. В Android [выбор драйвера](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/hardware/aw/wireless/hwinfo/libhwinfo.c#L164) для второго кода ведёт к `aic8800_fdrv`. Ревизию чипа эти два кода не определяют. |
| USB и пульт | В наборе есть исходники контроллеров EHCI/OHCI, USB-сети и HDMI-CEC. Привязка портов, режимы питания и раскладка TVM Remote Keyboard `1D5A:C081` у DEXP остаются неизвестными. [Владелец другой DZ-432](https://4pda.to/forum/index.php?showtopic=1067484&st=1140) сообщил, что с прошивкой для TX68 подключился Wi-Fi, но перестали определяться USB-накопители. |
| Видео, графика и звук | Проверены описания OMX и Codec2, исходники компонентов AVC, HEVC и VP9, аудио H618, HDMI-CEC и сведения о версиях Mali. Для AVC и HEVC в обоих XML указана точка производительности 1920×1080 при 50 кадрах/с. Она не задаёт предел. Воспроизведение 1080p60 на DZ-432 ещё не проверялось. Комплект библиотек GPU и видео DEXP отсутствует. |

### Сверка драйверов с показаниями B4

В диагностике идентификаторы SDIO и имена драйверов берутся вместе из `uevent`. Для каждой пары [проверка исходников](../tools/review_h618.py) связывает определение имени в заголовке, поле `.name`, ссылку `.id_table` и запись в самой таблице.

| Что показала приставка | Где совпало в исходниках H618 | Граница проверки |
| --- | --- | --- |
| `544A:0146` и `aicbsp_sdio` | [Имя](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/kernel/linux-5.4/drivers/net/wireless/aic8800/aic8800_bsp/aicsdio.h#L19) и [таблица BSP](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/kernel/linux-5.4/drivers/net/wireless/aic8800/aic8800_bsp/aicsdio.c#L300-L316) | Идентификатор и имя при инициализации |
| `5449:0145` и `aicwf_sdio` | [Имя](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/kernel/linux-5.4/drivers/net/wireless/aic8800/aic8800_fdrv/aicwf_sdio.h#L18) и [рабочая таблица](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/kernel/linux-5.4/drivers/net/wireless/aic8800/aic8800_fdrv/aicwf_sdio.c#L362-L378) | Идентификатор и имя в рабочем режиме, в том числе имя драйвера `wlan0` |
| В 1.1 есть `aic8800_btlpm`, поле Bluetooth пустое. В 2.0 указан AIC и включена поддержка Bluetooth | В таблице [libhwinfo](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/hardware/aw/wireless/hwinfo/libhwinfo.c#L107-L164) для `5449:0145` выбраны `aic8800_fdrv` и производитель `aic` с поддержкой Bluetooth. Ему соответствует [libbt-aic.so](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/hardware/aw/wireless/bluetooth/libbt/vendor/aic/Android.mk#L74-L82) | В 2.0 библиотека читается. В ZIP предусмотрена только её контрольная сумма. Нужна проверка соединения и выхода из сна |

У p1, p2, p7 и p7l в исходных описаниях указаны шина WLAN 1, UART 1, включение Wi-Fi на PG18 и пробуждение через PG15, оба сигнала активны высоким уровнем. Сброс Bluetooth на PG19 активен низким, `bt_wake` на PG17 — высоким. У `bt_hostwake` на PG16 [полярность различается](#как-различаются-платы). Сам [драйвер](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/kernel/linux-5.4/drivers/net/wireless/aic8800/aic8800_btlpm/aic8800_btlpm.c#L786-L918) допускает переопределение уровней параметром `assert_level`. Подключение этих линий и настройки на B4 пока неизвестны.

**Уточнение по Ethernet.** В `Probe.modules()` версии 1.1 данные из `/proc/modules` и имена из `/sys/module` объединяются без указания источника. [В ядре](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/kernel/linux-5.4/Documentation/ABI/stable/sysfs-module#L5-L13) второй каталог может включать встроенные драйверы. У [r8152](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/kernel/linux-5.4/drivers/net/usb/r8152.c#L5857) объявлена версия. Поэтому прежний вывод о подтверждённом отдельном `r8152.ko` у DEXP снят. Для этого нужны исходный список загруженных модулей и сведения о конфигурации ядра. Какой драйвер обслуживает проводной порт, по этому экрану установить нельзя.

### Проверка файлов драйверов

[Разбор файлов](../tools/stock_dz432.py) читает заголовок ELF и секцию `.modinfo` модулей без их запуска. Он различает архитектуру, релиз ядра из [vermagic](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/kernel/linux-5.4/include/linux/vermagic.h), признак `modversions`, внутреннее имя при наличии, зависимости и [объявления SDIO](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/kernel/linux-5.4/scripts/mod/file2alias.c#L815-L830). Общая маска без точной пары производителя и устройства не засчитывается как явное объявление. Отсутствие такой записи само по себе не исключает поддержку.

В исходной конфигурации H618 включён `CONFIG_MODVERSIONS`. Для подтверждения совместимости [важны также версии символов ядра](https://source.android.com/docs/core/architecture/kernel/loadable-kernel-modules). Проверка имён и релиза их не заменяет. По ABI приложений архитектуру ядра не выбирали. Для библиотек проверяется только соответствие разрядности заголовка каталогу `lib` или `lib64`.

Для контрольной проверки взяты два заведомо сторонних файла из [набора R818](https://github.com/DongshanPI/TinaSDK_R818-DshanPI-ROSx/tree/3fe411ad79df1bdfe8f233f015bf13ec7a5e6c9d/lichee/linux-4.9/drivers/net/wireless/aic8800). У `aic8800_bsp.ko` и `aic8800_btlpm.ko` обнаружен AArch64 и релиз `4.9.191`. У второго видна зависимость от первого. Результат сверили с `readelf`, а также при чтении раздельно, из каталога и из ZIP. Эти файлы не относятся к DZ-432 и в проект не добавлены.

### Радиомодуль AW869A

На металлическом экране рядом со слотом карты памяти читается `AW869A WiFi6`. В [спецификации Allwinner от 14 октября 2024 года](https://fccid.io/m/b16603993f07640385676f2c4549dceaa073d19eb44d8bac682af82886b9b189.pdf#page=2) для AW869A указан AIC8800D40 с Wi-Fi по SDIO и Bluetooth по UART. В [документе 2021 года](https://fccid.io/m/a19b728c37e082800bde17532415d96f728db81db522f8095972ec6df62b0c3d.pdf#page=5) для того же обозначения приведён SDIO 2.0. Для экземпляра владельца подтверждены надпись на модуле, пары кодов и имён драйверов SDIO. Внутренний вариант кристалла, ревизия U02/U03/U04 и возможности Bluetooth требуют проверки по заводским данным. Снимать экран модуля для этого не требуется.

В исходниках H618 правила для [Wi-Fi](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/hardware/aw/wireless/wlan/firmware/aic/device-aic.mk#L17) и [Bluetooth](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/hardware/aw/wireless/bluetooth/firmware/aic/aic-bt.mk#L17) копируют файлы в `vendor/etc/firmware`. В Android target-files проверяются пути `VENDOR/etc/firmware/` и `SYSTEM/vendor/etc/firmware/`. Содержимое двух путей не объединяется.

### Файлы AIC8800D

[Таблицы рабочего режима](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/kernel/linux-5.4/drivers/net/wireless/aic8800/aic8800_bsp/aic_bsp_8800d.c#L51) и [выбор по версии чипа](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/kernel/linux-5.4/drivers/net/wireless/aic8800/aic8800_bsp/aic_bsp_8800d.c#L272) проверены вместе с файлами из этого же коммита.

| Ревизия в драйвере | Bluetooth | Wi-Fi |
| --- | --- | --- |
| U02 | `fw_adid.bin`, `fw_patch.bin`, `fw_patch_table.bin` | `fmacfw.bin` |
| U03 и U04 | `fw_adid_u03.bin`, `fw_patch_u03.bin`, `fw_patch_table_u03.bin` | `fmacfw.bin` |

Проверены все семь двоичных файлов и `aic_userconfig.txt`. Выбор таблицы зависит от ревизии, которую драйвер читает у самого чипа. Экспорт подтвердил имена и содержимое файлов на приставке. Какую таблицу фактически выбрал драйвер DEXP, неизвестно. Режим радиотестов в подбор не входит.

Для каждой таблицы поле `missing_by_table` перечисляет недостающие файлы. Если в каталоге присутствует только часть имён из каждой таблицы, выдаётся предупреждение. В `full_reference_matches` попадают только наборы с совпадением всех восьми SHA-256, включая файл конфигурации. Даже полное совпадение с Apollo или Radxa не подтверждает происхождение из заводской системы DZ-432. Флаг `chip_revision` остаётся `unknown`.

## Сверка с TX68 и разметкой Apollo

Проверены [файлы для упаковки Android из проекта TX68](https://github.com/minhdangoz/build/tree/9a3fdd65f3b438bf20839271b6d9644b106c9d89/tx68/android-pack/pack_out) и две схемы разделов для каждой из четырёх плат Apollo. В [перечне](dz432-reference.json) зафиксированы версии, пути и SHA-256 для 21 файла, включая повторно проверенный `BoardConfig.mk`. Исходные файлы и образы в репозиторий не добавлялись.

### Что совпало и где расходятся данные

| Что проверили | Результат |
| --- | --- |
| Базовое дерево `sunxi.fex` из TX68 | Внутри находится DTB. Модель `sun50iw9` и обе строки совместимости совпали с диагностикой DZ-432. Контроллер `sdmmc@4022000` с шиной 8 бит помечен как отключённый. На приставке работает eMMC BJTD4R. Нужен результат после правок загрузчика. |
| Питание | В DTB указан AXP1530, в отдельном `p1.dtbo` указан AXP806. [Проверка по маркировке AXP313A](#контроллер-питания-axp313a) выявила разные ссылки на питание процессора. В [исходнике наложения](https://github.com/minhdangoz/build/blob/9a3fdd65f3b438bf20839271b6d9644b106c9d89/tx68/android-pack/pack_out/p1.dts) идентификаторы платы приведены как пример. Какое наложение выбирается при старте, неизвестно. |
| USB и карта памяти | Восемь узлов EHCI и OHCI в основном дереве ссылаются на один источник питания с управляющей линией PH8. Это четыре пары контроллеров. По ним нельзя установить число физических гнёзд. Вход карты PI16 с низким активным уровнем, сигнал пробуждения Bluetooth PG16 с высоким. Эта пара совпадает с p7l. При этом для HDMI-CEC в файле TX68 указано 0, в [p7l](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/device/config/chips/h618/configs/p7l/linux-5.4/board.dts) указано 1. |
| Таблица `sunxi_gpt.fex` | В основной GPT верны обе CRC32, найдено 25 разделов. Среди них все девять имён из диагностики. В заголовке указан диск 7,28 ГиБ. Один только том данных на DZ-432 показывал 25,7 ГиБ. Файл может быть шаблоном до расширения. Его размеры нельзя переносить на приставку. Резервной GPT в этом фрагменте нет. |
| Четыре файла Android для p1, p2, p7, p7l | В [BoardConfig.mk](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/device/softwinner/apollo/BoardConfig.mk#L71) для упаковки подключается `system/sys_partition.fex`. У всех четырёх совпали с GPT TX68 порядок 25 имён и размеры 24 фиксированных разделов. Размер последнего `UDISK` в текстовых схемах не задан. |
| Четыре файла из `longan/.../configs/<плата>/android/` | В каждом 17 разделов. Есть `super`, но нет восьми известных имён с суффиксами `_a` и `_b`. Использовать их как готовую схему DZ-432 нельзя. |

[Автор проекта TX68](https://github.com/minhdangoz/build/blob/9a3fdd65f3b438bf20839271b6d9644b106c9d89/docs/TX68_HARDWARE.md#L294) описывает плату `m1k_go` и накопители HAG4a2 и CJNB4R. На исследуемой DZ-432 B4 стоит Samsung KLMBG2JETD-B041, 32 ГБ. В штатной системе этот накопитель определился как `BJTD4R`. Номинальный объём не задаёт точные границы разделов.

### Контроллер питания AXP313A

На макроснимке экземпляра DZ-432 от 26 декабря 2026 года видна маркировка `AXP313A`. [Allwinner](https://www.allwinnertech.com/index.php?a=index&c=product&id=129) указывает этот чип в линейке контроллеров питания. [Разработчики драйвера Linux](https://lists.openwall.net/linux-kernel/2023/05/24/2) отмечают, что в исходниках производителя для него, вероятно, использовано имя AXP1530. Это основание для проверки обоих обозначений. Подменять строку совместимости при сборке по одному снимку нельзя.

В проверенном дереве Android 12 для H618 [конфигурация ядра](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/kernel/linux-5.4/arch/arm64/configs/sun50iw9p1smp_h618_android_defconfig#L321-L326) включает `CONFIG_MFD_AXP2101_I2C` и `CONFIG_REGULATOR_AXP2101`. [Драйвер I²C](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/kernel/linux-5.4/drivers/mfd/axp2101-i2c.c#L70) сопоставляет `x-powers,axp1530` с `AXP1530_ID`. Для этого идентификатора есть [ветка инициализации](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/kernel/linux-5.4/drivers/mfd/axp2101.c#L2900-L2905) и [таблица регуляторов](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/kernel/linux-5.4/drivers/regulator/axp2101-regulator.c#L670-L680). В описаниях p1, p2, p7 и [p7l](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/device/config/chips/h618/configs/p7l/linux-5.4/board.dts#L620-L623) встречается одно и то же имя. Оно не определяет ревизию.

| Файл TX68 | Строка совместимости | Адрес | Ссылка `cpu-supply` |
| --- | --- | --- | --- |
| `sunxi.fex` | `x-powers,axp1530` | `0x36` | `/cpus/cpu@0` → `axp1530-dcdc2` |
| `p1.dtbo` | `x-powers,axp806` | `0x36` | `/fragment@2/__overlay__` → `axp806-dcdca` |

В отчёте `power_nodes` хранит путь к контроллеру и первичное сопоставление маркировки. `marking` означает совпадение имени с надписью, `possible_bsp_name` — имя AXP1530, `other` — другое обозначение. В `cpu_supplies` ссылка разрешается только внутри своего дерева. Для наложения требуется локальная запись `__local_fixups__`, иначе значение остаётся `null`. В этом режиме `review_dz432.py` читает файлы раздельно. Выбор наложения загрузчиком, связь выходов с потребителями и напряжения на самой DZ-432 по этим сведениям не установлены.

### Передний индикатор

На фотографиях DZ-432 читается `FD650B-S`. По [описанию микросхемы](https://www.mikrocontroller.net/attachment/541976/FD650_DATASHEET.pdf) она управляет светодиодным индикатором и поддерживает опрос клавиш. Наличие кнопок на плате и подключение линий по этим фотографиям установить нельзя. Код внутренней наклейки сам по себе не подтверждает ревизию платы.

В проверенном `sunxi.fex` **TX68** узел `/soc@3000000/fd650` имеет `compatible = "oranth,fd650"` и `status = "okay"`. В нём CLK подключён к PI11, DAT к PI12. Обе линии ссылаются на контроллер `allwinner,sun50iw9-pinctrl`. Для DZ-432 обе линии неизвестны. Параметры TX68 не переносились.

Для каждого базового дерева раздел `fd650` отчёта показывает путь, свойство `status` узла и линии `clk` и `dat`. Он появляется только для указанной строки совместимости. При отсутствии линии, неизвестном контроллере или неподдерживаемом формате GPIO, в том числе из семи ячеек, значение линии равно `null`. Наличие узла в файле не подтверждает загрузку драйвера на устройстве.

### Драйверы и пульт

В [драйвере Radxa](https://github.com/radxa-pkg/aic8800/blob/d0b8883ce132d1d80b81ba1677a62ddf1f1d2cd9/src/SDIO/driver_fw/driver/aic8800/aic8800_bsp/aicsdio.c#L258) код `5449:0145` ведёт к AIC8801. В исходниках SINOVOIP для той же аппаратной семьи используется обозначение AIC8800D. [Ревизия U02, U03 или U04](https://github.com/radxa-pkg/aic8800/blob/d0b8883ce132d1d80b81ba1677a62ddf1f1d2cd9/src/SDIO/driver_fw/driver/aic8800/aic8800_bsp/aic_bsp_driver.c#L2086) определяется отдельно. Сопоставлены восемь одноимённых файлов из каждого набора. Байты совпали только у `fw_adid.bin` и `fw_adid_u03.bin`. Оба патча, обе таблицы, `fmacfw.bin` и `aic_userconfig.txt` различаются. Версия для DEXP остаётся неизвестной.

У [G20BTS Keyboard](https://community.volumio.com/t/added-support-of-bluetooth-remote-g20bts-pro-to-my-volumio-on-rpi4/59602) встречается та же пара `1D5A:C081`, что у TVM Remote Keyboard. Чужую [раскладку Android](https://source.android.com/docs/core/interaction/input/key-layout-files) по одним идентификаторам не выбирали.

## Что подтверждено по драйверам и обновлению

Для сравнения использованы исходники Apollo, два примера раскладки с идентификатором пульта и отдельные файлы TX68. Это разные устройства. Системных файлов самой DZ-432 B4 в этой выборке нет.

### Видео на штатной системе B4

На странице 6 из 8 диагностики VΛRDEN на `DZ-432_TVM1_261013` видны следующие имена. Экран показывает [обычный список кодеков Android](https://developer.android.com/reference/android/media/MediaCodecList#REGULAR_CODECS). Пометка [HW](https://developer.android.com/reference/android/media/MediaCodecInfo#isHardwareAccelerated()) отражает сведения, заявленные производителем.

| Формат | Имя с пометкой HW | Другие имена на экране |
| --- | --- | --- |
| `video/avc` | `OMX.allwinner.video.decoder.avc` | `c2.android.avc.decoder`, `OMX.google.h264.decoder` |
| `video/hevc` | `OMX.allwinner.video.decoder.hevc` | `c2.android.hevc.decoder`, `OMX.google.hevc.decoder` |
| `video/av01` | Нет данных | Нет данных |
| `video/x-vnd.on2.vp9` | `OMX.allwinner.video.decoder.vp9` | — |
| `video/x-vnd.on2.vp8` | `OMX.allwinner.video.decoder.vp8` | `c2.android.vp8.decoder`, `OMX.google.vp8.decoder` |
| `video/dolby-vision` | Нет данных | Нет данных |
| `video/mpeg2` | `OMX.allwinner.video.decoder.mpeg2` | — |

Все пять пар «формат и имя с HW» найдены в основном `media_codecs.xml` Apollo. Для каждого XML [проверка](../tools/review_vendor.py) помещает совпадающие объявления в `stock_hw_names`. Она пропускает кодировщики, записи с `update` и одноимённые декодеры с другим типом. Совпадение имён не доказывает, что библиотеки и прошивки одинаковы. Для AV1 и Dolby Vision отсутствие данных на экране оставляет вопрос о поддержке открытым. Во время просмотра в Wink и VK Видео ещё предстоит измерить частоту и пропуски кадров и записать имя используемого декодера.

### Экран и декодирование

В [описании экрана](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/device/softwinner/apollo/common/display/config.mk#L6-L24) включены графический пакет, компоновщик слоёв и распределитель буферов. Для [32-битного варианта](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/hardware/aw/gpu/product_config.mk#L40-L55) предусмотрен `vendor/lib/egl/libGLES_mali.so`. [При запуске](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/device/softwinner/apollo/common/system/init.sun50iw9p1.rc#L51-L53) есть отдельный запрос на загрузку `mali_kbase.ko`. Из наличия одного файла нельзя заключить, что запущены все три компонента.

В [правилах мультимедиа](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/device/softwinner/apollo/common/media/config.mk) есть безусловное копирование двух XML в `vendor/etc`. Копирование отдельного описания Codec2 и включение службы в этом фрагменте зависят от условия. На B4 видны компоненты `c2.android` для AVC, HEVC и VP8. Наличие отдельной службы Allwinner Codec2 пока не подтверждено.

| Apollo · [media_codecs.xml](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/device/softwinner/apollo/common/media/codec/media_codecs.xml#L101-L232) | AVC | HEVC | VP9 | VP8 | MPEG-2 |
| --- | --- | --- | --- | --- | --- |
| Размер блока в пикселях | 16 × 16 | 16 × 16 | 16 × 16 | 16 × 16 | 16 × 16 |
| Верхняя граница блоков в секунду | 489 600 | 489 600 | 489 600 | 489 600 | 489 600 |
| Явная точка производительности 1920 × 1080 | 50 кадров/с | 50 кадров/с | Нет | 50 кадров/с | 50 кадров/с |

Для кадра 1920 × 1080 нужны 120 × 68 блоков с [округлением вверх](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/frameworks/base/media/java/android/media/MediaCodecInfo.java#L1678-L1689). Для 60 кадров/с получается 489 600 блоков/с. Совпадение одного ограничения не гарантирует частоту. Поля [measured-frame-rate](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/device/softwinner/apollo/common/media/codec/media_codecs_performance.xml#L46-L80) для AVC, HEVC и VP9 относятся в том числе к **1920 × 1088**. Утилита оставляет размеры без округления и отдельно выводит каждое объявление и уточнение. Для B4 [оба XML сверены](#проверка-архива-с-приставки). Остаются замеры фактического декодера, пропусков кадров и частоты HDMI.

### Пульт TVM

На странице 7 из 8 диагностики зафиксировано одно событие от `TVM Remote Keyboard [1D5A / C081]`. Кнопка «вправо» дала [скан-код](https://developer.android.com/reference/android/view/KeyEvent#getScanCode()) `106` и код Android `KEYCODE_DPAD_RIGHT`. На этом же экране перечислены `sunxi-ir [0001 / 0001]`, `sunxi-ir-uinput [0000 / 0000]` и `virtual-search [18D1 / 0100]`. Этот кадр не проверяет работу остальных кнопок, сопряжение и выход из сна.

В обеих раскладках ниже скан-коду `106` соответствует `DPAD_RIGHT`. Для каждого файла поле `observed_right.comparison` содержит `match` при совпадении, `different` при другом назначении и `not_listed` при отсутствии кода. Запись `key usage 106` обозначает HID usage и не считается скан-кодом.

[Android 12](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/frameworks/native/libs/input/InputDevice.cpp#L54-L82) проверяет вариант с версией устройства, затем только с парой VID/PID и затем с именем устройства. Версия пульта не установлена. Два открытых примера для `1D5A:C081` расходятся по коду 139. В [примере JMGO](https://github.com/Project-Lumen-OS/lumen-os/blob/2083b1b74efc32ad7409f063da0ddd5cdc0eaafc/devices/kd11cn/image/keylayout/jmgo_Vendor_1d5a_Product_c081.kl) это MENU, в [примере HY350MAX](https://github.com/asrma7/HY350MAX-Mic-Fix/blob/7c80784fbf6ac9f54ce1a9e8f022f693562b4023/system/usr/keylayout/Vendor_1d5a_Product_c081.kl) — SETTINGS. Также отличаются коды 61 и 217. Обе раскладки сторонние. Штатные назначения кнопок DEXP по ним не выбирались.

### Модули и восстановление

[Конфигурация Apollo](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/device/softwinner/apollo/BoardConfig.mk#L104-L142) выделяет под модули ядра `vendor_dlkm`. В [таблице монтирования](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/device/softwinner/apollo/common/storage/fstab.sun50iw9p1#L5-L17) четыре логических раздела со сменой слота — `system`, `vendor`, `vendor_dlkm`, `product`. Для варианта с Virtual A/B [правила обновления](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/device/softwinner/apollo/common/storage/config.mk#L3-L51) перечисляют все четыре, а также `boot`, `vendor_boot`, `dtbo`, `vbmeta`, `vbmeta_vendor` и `vbmeta_system`. На B4 диагностика подтверждает только часть структуры. Список Apollo не подставляется за производителя.

В конфигурации ядра H618 [поддержка USB-накопителей и модулей контроллеров](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/kernel/linux-5.4/arch/arm64/configs/sun50iw9p1smp_h618_android_defconfig#L421-L464) задаётся разными параметрами. [В сценарии поздней загрузки](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/device/softwinner/apollo/common/system/init.secondmodules.rc) команды для USB закомментированы. Активен запрос `gpio-sunxi.ko`. Такие комментарии не доказывают отсутствие драйверов при другом способе загрузки. Настройка `voldmanaged=usb:auto` касается томов Android и не доказывает доступ к флешке после отказа основной ОС.

В полном инженерном архиве сравниваются [группы разделов](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/build/make/core/Makefile#L4781-L4806), фактические образы, список A/B и [манифест обновления](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/system/update_engine/update_metadata.proto#L324-L356). У совпадающей пары проверяются также размеры групп. Модули в `modules.load` проверяются по именам в том же каталоге. При прямом запросе из init учитывается [перенос модулей в vendor_dlkm](https://source.android.com/docs/core/architecture/partitions/vendor-odm-dlkm-partition). Пустой список ошибок не подтверждает возможность отката, подпись или доступность загрузчика.

На тестовой упаковке дерева TX68 с наложением p1 проверка выявила четыре причины для остановки. Распознано чужое дерево, отключён контроллер eMMC, у наложения другой контроллер питания и его имя расходится с AXP313A. [Владелец DZ-432](https://4pda.to/forum/index.php?showtopic=1067484&st=1160) также описывает проблемы с USB при попытках запустить другие сборки. Точная ревизия той приставки неизвестна.

### Как проверить новый комплект без сборки

[Утилита](../tools/review_dz432.py) работает с отдельными файлами. В примере `PACK` указывает на каталог `tx68/android-pack/pack_out` из указанной выше версии, а `RADIO` на каталог с файлами радиомодуля. Можно передать только доступные аргументы.

```bash
python3 tools/review_dz432.py --dtb "$PACK/sunxi.fex" --dtbo "$PACK/p1.dtbo" \
  --gpt "$PACK/sunxi_gpt.fex" --fex "$PACK/sys_partition.fex" --radio "$RADIO"
python3 tests/review_dz432_test.py
```

Для примера TX68 ожидается код 2. Отчёт отмечает известное чужое дерево, отключённый контроллер памяти, смену обозначения контроллера питания, расхождение AXP806 с маркировкой на фото и слишком маленькую таблицу диска. Код 0 означает только отсутствие обнаруженных расхождений во входных данных. Поля `usb_ready` и `device_tested` остаются ложными.

Вместо `--dtb` можно передать `--vendor-boot vendor_boot.img` для [заголовков Android v3/v4](https://source.android.com/docs/core/architecture/partitions/vendor-boot-partitions). Поддерживаются [FDT v17](https://devicetree-specification.readthedocs.io/en/stable/flattened-format.html), несколько последовательных деревьев и [таблицы Android v0](https://source.android.com/docs/core/architecture/dto/partitions) без сжатия. `review_dz432.py` рассматривает наложения по отдельности. Для [первичной GPT](https://uefi.org/specs/UEFI/2.10/05_GUID_Partition_Table_Format.html) нужен файл с началом диска от LBA 0, секторами 512 байт и полной таблицей записей. Чтение файла ограничено 4 МиБ. Физические диски, пакеты OTA и установщики сюда не передают.

### Проверка выбранного наложения на копии дерева

[simulate_dz432.py](../tools/simulate_dz432.py) читает одно дерево из DTB или `vendor_boot`. При передаче `--dtbo` утилита вызывает [fdtoverlay](https://github.com/dgibson/dtc/tree/2d10aa2afe35527728db30b35ec491ecb6959e5c) из системы разработки во временном каталоге. Для таблиц с несколькими записями укажите `--base-index` и `--overlay-index` для нужных таблиц. Нумерация начинается с нуля. Выбор загрузчика по ID или ревизии автоматически не угадывается.

```bash
python3 tools/simulate_dz432.py --dtb "$PACK/sunxi.fex" --dtbo "$PACK/p1.dtbo" \
  --gpt "$PACK/sunxi_gpt.fex" --fex "$PACK/sys_partition.fex"
python3 tests/simulate_dz432_test.py
```

На [контрольных файлах TX68](https://github.com/minhdangoz/build/tree/9a3fdd65f3b438bf20839271b6d9644b106c9d89/tx68/android-pack/pack_out) с fdtoverlay 1.7.2 поле `changes` содержит две группы.

| Что сравнивали | До p1 | После p1 |
|---|---|---|
| Контроллер питания | `x-powers,axp1530` | `x-powers,axp806` |
| Питание CPU0 | `axp1530-dcdc2` | `axp806-dcdca` |

SHA-256 полученного дерева `724d5542181b2328643ae75ece5554f430ad111d31260bef063651b7c45da6e5`. Ожидаемый код 2. В отчёте четыре замечания. Сохранился признак стороннего дерева, название контроллера отличается от AXP313A, eMMC остаётся отключённой в дереве, размер диска из GPT меньше наблюдаемого раздела данных. Загрузчик может изменять дерево и разметку. Код 0 означает отсутствие обнаруженных проблем в просмотренных полях. Реальная загрузка, проверка подписи и восстановление остаются за пределами моделирования.

### Сопоставление с 6521

[Владелец DZ-432 в сообщении №1158](https://4pda.to/forum/index.php?showtopic=1067484&st=1140) указал AW869A и описал запуск варианта 6521 с карты в режиме StartUp, подключение Wi-Fi и Bluetooth-пульта. В сообщении №1153 другой владелец той же модели сообщает о проблеме с USB на первом варианте из списка без указания точной версии. Данные о двух результатах относятся к разным экземплярам. Ни один из этих постов не подтверждает маркировку `JH-H618-DZ-432-B4-V1.0`. Наличие нескольких вариантов платы DEXP также не установлено.

На [странице TX68](https://slimboxtv.ru/tanix-tx68/) 6521, 6521QF и 8800 разделены. Первым для проверки выбран `sbx_tanix_tx68_6521_atv_12_17.zip` из [папки 6521](https://disk.yandex.ru/d/ESEyfibn30SpfQ). Указание 12.17 относится к выпуску slimBOXtv. В [первом прогоне на настоящем архиве](https://github.com/meloyshin6-commits/dexp-launcher/actions/runs/51970892892/job/160685316002) найдены 25 разделов первичной GPT, семь записей FDT, среди которых два уникальных базовых дерева и одно уникальное наложение. В [описании образца](tx68-6521-reference.json) закреплены SHA-256 ZIP, IMG, базового дерева с USB и наложения. Выбор по контрольной сумме позволяет воспроизвести эксперимент независимо от порядка записей. Сторонние образы в репозиторий не включены.

### Проверка архива 6521 по закреплённым контрольным суммам

[Второй прогон на GitHub](https://github.com/meloyshin6-commits/dexp-launcher/actions/runs/51971176880/job/160686218051) повторно прочитал ZIP и IMG с теми же SHA-256. [Машинный отчёт](tx68-6521-survey.json) разделяет найденные настройки и один расчётный сценарий. В корне отчёта перечислены исходные структуры. В `scenario` показан результат применения конкретного наложения к копии базового дерева с USB. В записи `unverified_android_labels` видны метки release 12 и SDK 31. Найденные текстовые поля не проверяют загруженную систему.

| Узел | Результат расчёта | Что проверить на B4 |
|---|---|---|
| Питание CPU | AXP1530 DCDC2 сменился на AXP806 DCDCA | Применяется ли именно это наложение при старте, как устроено питание AXP313A |
| eMMC | `sdmmc@4022000` остался выключенным в дереве | Правит ли его загрузчик до запуска ядра |
| USB | Четыре пары EHCI/OHCI включены с общей линией PH8, активный высокий уровень | Реальное управление питанием, чтение накопителя во всех трёх разъёмах |
| microSD и Bluetooth | PI16, низкий уровень, и PG16, высокий уровень | Совпало с сигналами образца Apollo p7l. Полная разводка не установлена |
| Диск | 25 разделов первичной GPT совпали с образцом упаковки TX68 по порядку и размерам | Фактический размер после инициализации, резервная GPT |

Моделирование выполнялось на компьютере с fdtoverlay 1.7.2. Переключения слотов, записи на DEXP и загрузки Android из полученного дерева не было. Проверка USB на этом этапе не установила причину описанного на форуме сбоя.

### Откуда берётся размер диска в 6521

[Третий прогон 6521](https://github.com/meloyshin6-commits/dexp-launcher/actions/runs/51972210728/job/160689454974) подтвердил те же контрольные суммы обоих файлов, семь позиций деревьев и первичную GPT. Внутри IMG заголовок `vendor_boot` v3 находится на смещении 91 174 912 байт. Его дерево начинается с 91 181 056 и совпадает по SHA-256 с выбранным для расчёта деревом. В таблице DTBO на 1 912 729 600 также найдено именно наложение из эксперимента. Его ID `0x6800` и ревизия `0x01000200` относятся к записи таблицы. Нельзя по ним установить маркировку платы или решение загрузчика.

В разделе `scenario.reference_conditions` отчёта ключ `mmc2` совпал с путём `/soc@3000000/sdmmc@4022000`, у которого исходное состояние `disabled`. Если используется проверенная ниже логика и eMMC обнаружена, загрузчик может изменить это состояние. При распознавании контроллера питания как `axp1530` в сопоставленном коде есть путь без замены на AXP806.

На компьютере сопоставлены первичная GPT 6521, `sunxi_gpt.fex` и `sys_partition.fex` из сравнительного набора TX68. У GPT совпали порядок и размеры всех 25 разделов, включая `UDISK` размером 4 185 374 208 байт. В текстовом файле те же 24 фиксированных размера, для последнего раздела размер не задан. Обе таблицы GPT описывают 7 818 182 656 байт до возможной адаптации к накопителю.

В открытом U-Boot для H618 есть два разных действия.

- При [производственной записи с карты](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/brandy/brandy-2.0/u-boot-2018/sprite/sprite_main.c#L174-L204) используется операция стирания и при включённой записи разделов вызывается преобразование [из Sunxi MBR в GPT](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/brandy/brandy-2.0/u-boot-2018/sprite/sprite_download.c#L724-L732). Код [читает объём носителя](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/brandy/brandy-2.0/u-boot-2018/sprite/sprite_download.c#L419-L430), [оставляет место под резервную GPT](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/brandy/brandy-2.0/u-boot-2018/sprite/sprite_download.c#L611-L619) и [доводит последний раздел до последнего доступного сектора](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/brandy/brandy-2.0/u-boot-2018/sprite/sprite_download.c#L637-L644). Это не подтверждает вызов того же кода при простом запуске с microSD или при обновлении из меню.
- В [ветви обновления GPT](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/brandy/brandy-2.0/u-boot-2018/sprite/sprite_download.c#L839-L868) при обычной загрузке возможна смена имени `UDISK` на [`userdata`](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/brandy/brandy-2.0/u-boot-2018/configs/sun50iw9p1_android11_defconfig). Сама смена имени границу раздела не меняет.

[Анализатор](../tools/sunxi_layout.py) читает [оглавление IMAGEWTY](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/brandy/brandy-2.0/u-boot-2018/sprite/firmware/imagefile_new.h#L78-L95) и ищет [отдельные таблицы Sunxi](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/brandy/brandy-2.0/u-boot-2018/include/sunxi_mbr.h#L28-L74). Он проверяет CRC32, границы и порядок разделов. При совпадении 24 фиксированных размеров он всё равно сохраняет разные варианты границ и последнего размера. Точные размеры eMMC на B4 после изменения разметки, пригодность пакета для штатного USB-обновления и восстановление не проверены.

### Сверка копий разметки в установщике 6521

[Проверка 07ee67c](https://github.com/meloyshin6-commits/dexp-launcher/actions/runs/51973394180/job/160693191764) читается в [отчёте](tx68-6521-survey.json) по ключу `sunxi_layout`. Оглавление содержит 45 записей. GPT длиной 8192 байта начинается на позиции 3 720 192. Следом идёт MBR длиной 65 536 байт, в который точно попали все четыре копии. Таблица пакета находится на смещении 1024 байта. Поле размера заголовка равно 96. Поиск каждого экземпляра MBR и проверка CRC32 по 16 380 байтам после поля CRC проводились отдельно от чтения оглавления.

| Что сравнили | Результат |
|---|---|
| Копии Sunxi MBR | Четыре последовательных блока по 16 КиБ на смещениях 3 728 384, 3 744 768, 3 761 152 и 3 777 536. Индексы 0–3. У всех верна CRC32 и совпадает разметка |
| Порядок и размер | 25 имён в том же порядке, что в первичной GPT образа. Размеры первых 24 разделов равны. Все девять имён из диагностики DEXP присутствуют |
| Последний раздел | В MBR начало `UDISK` на секторе 7 054 336, длина 0. В GPT длина 4 185 374 208 байт. Ноль в поле длины не показывает ни объём eMMC, ни результат очистки |
| Сравнение адресов | У всех 25 разделов в отдельном образце `sunxi_gpt.fex` из TX68 начало дальше на 40 960 секторов по 512 байт (20 МиБ), чем в MBR из архива. Сравнение с отдельным образцом не устанавливает смещение в загрузчике B4 |

Данные согласуются с возможностью расчёта последнего раздела при записи. Свободный объём после установки из них предсказать нельзя. Очистка `userdata`, замена активной системы и сохранение резервной системы для отката — отдельные решения. Программы анализа ничего не записывают на устройство.

### Что загрузчик H618 может изменить при запуске

[Проверка ветвей](../tools/h618_boot_paths.py) сопоставляет адреса из `/aliases` с настоящими узлами конкретного дерева. Отдельно проверяются границы [vendor_boot v3/v4](https://source.android.com/docs/core/architecture/partitions/vendor-boot-partitions) и [таблиц DT v0](https://source.android.com/docs/core/architecture/dto/partitions). Сценарий разделяет начальное дерево и передачу параметров ядру. Загрузчик может заменить дерево между этими шагами.

- В [конфигурации H618](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/device/config/chips/h618/configs/default/BoardConfig_android-5.4.mk#L3-L4) выбран [профиль sun50iw9p1_android11](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/brandy/brandy-2.0/u-boot-2018/configs/sun50iw9p1_android11_defconfig). У сравниваемого [набора TX68](https://github.com/minhdangoz/build/blob/9a3fdd65f3b438bf20839271b6d9644b106c9d89/tx68/android-pack/pack_out/BoardConfig_android-5.4.mk#L4) профиль android12. Идентичность загрузчиков не установлена.
- В [драйвере питания](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/brandy/brandy-2.0/u-boot-2018/drivers/sunxi_power/pmu_axp1530.c#L116-L135) AXP313A распознаётся вместе с AXP1530, и драйвер возвращает имя `axp1530`. [Проверка pmu0](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/brandy/brandy-2.0/u-boot-2018/arch/arm/mach-sunxi/board_sun50iw9.c#L19-L41) сравнивает его с первым compatible. При совпадении [обычная загрузка](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/brandy/brandy-2.0/u-boot-2018/board/sunxi/board.c#L264-L274) пропускает наложение. При несовпадении и исправном заголовке возможна попытка применения. ID таблицы сам по себе этот выбор не определяет.
- При [передаче дерева ядру](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/brandy/brandy-2.0/u-boot-2018/board/sunxi/board_common.c#L810-L818) и выборе STORAGE_EMMC [код проверяет устройство №2](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/brandy/brandy-2.0/u-boot-2018/board/sunxi/board_helper.c#L790-L819) и [включает mmc2](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/brandy/brandy-2.0/u-boot-2018/board/sunxi/board_helper.c#L853-L859). [Статус меняется](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/brandy/brandy-2.0/u-boot-2018/board/sunxi/board_helper.c#L95-L108) в рабочем дереве. Для SD действуют [другие условия](https://github.com/BPI-SINOVOIP/BPI-H618-Android12/blob/250eabfc529518b7f26432663ed0a867ab2f625d/longan/brandy/brandy-2.0/u-boot-2018/board/sunxi/board_helper.c#L868-L899).

Таким образом, в коде сравниваемого загрузчика существуют пути без замены питания и с включением eMMC. Проверить на реальной B4 нужно выбранное дерево, распознанный контроллер питания и состояние накопителя после запуска. Выбранный для эксперимента сценарий с принудительным наложением сохраняется для сравнения.

## Что нужно для завершения этапа

В [загрузках DNS](https://www.dns-shop.ru/product/driver/0e70674a5c34b23c/mediapleer-dexp-dz-432/) опубликованы инструкция и сертификат. В [ответе DNS](https://club.dns-shop.ru/discussions/t-136-mediapleeryi/618821-obnovlenie-programmnogo-obespecheniya-mediapleer-dexp-dz-432/) описано обновление по сети. Открытый комплект для сборки именно этой ревизии найти не удалось.

Для сверки нужен заводской пакет под `JH-H618-DZ-432-B4-V1.0` с данными о версии и происхождении либо исходный комплект производителя для Android 12. Нужно сопоставить DTB/DTBO, питание и память, загрузку, разметку, конфигурацию ядра и модули, системные библиотеки и настройку пульта. Даже полный архив обновления может содержать только готовые разделы. Для сборки по-прежнему нужен совместимый продукт Android с исходниками платформы и необходимыми компонентами производителя.

## Как повторить сверку исходников H618

[Перечень файлов](h618-reference.tsv) содержит пути, размеры и SHA-256. Утилита сверяет 240 файлов общим размером 4 076 119 байт. Результат в JSON описывает только эту версию исходников. Для готовой копии используют первую команду, для получения той же выборки в новом каталоге вне проекта — вторую.

```bash
python3 tools/review_h618.py --verify "$H618_SOURCE"
python3 tools/review_h618.py --fetch "$NEW_REFERENCE_DIR"
```

Проверка не запускает чужие программы и не подключает файлы к сборке. Девять автономных тестов запускаются командой `python3 tests/review_h618_test.py`. На момент сверки файлы получены через GitHub. Повторная загрузка проверена на сохранённых ответах, без второго обращения к серверу.
