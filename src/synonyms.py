"""Словарь синонимов предметных областей RU / KZ / EN и поиск понятий в запросе.

Это общий отраслевой словарь, а не подгонка под эталонные запросы. Каждая группа описывает
одно понятие (компетенцию, технологию или отрасль) и перечисляет, как его называют по-русски,
по-казахски и по-английски, включая аббревиатуры и разговорные варианты. В `related` указаны
смежные понятия: они участвуют в поиске с пониженным весом (например, «изображения» →
«компьютерное зрение», «глубокое обучение» → «машинное обучение»).

Совпадение ищется по основам слов (src.textproc.stem), поэтому падежи и опечатки после
исправления не мешают.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from src.textproc import stems as text_stems
from src.textproc import words as text_words

# (id, термины, связанные группы)
GROUPS: list[tuple[str, list[str], list[str]]] = [
    # ---------------------------------------------------------------- информационная безопасность
    ("cybersecurity", ["кибербезопасность", "информационная безопасность", "ИБ", "защита информации",
                       "cybersecurity", "cyber security", "information security", "infosec",
                       "киберқауіпсіздік", "ақпараттық қауіпсіздік"], []),
    ("siem", ["SIEM", "мониторинг событий безопасности", "корреляция событий", "security monitoring",
              "QRadar", "Splunk"], ["soc", "cybersecurity"]),
    ("soc", ["SOC", "центр мониторинга безопасности", "центр мониторинга кибербезопасности",
             "security operations center"], ["siem", "incident_response"]),
    ("pentest", ["пентест", "тестирование на проникновение", "penetration testing", "pentest",
                 "этичный хакинг", "ethical hacking", "red team", "поиск уязвимостей", "анализ защищенности"],
     ["cybersecurity"]),
    ("incident_response", ["реагирование на инциденты", "управление инцидентами ИБ", "incident response",
                           "расследование инцидентов", "форензика", "forensics"], ["soc"]),
    ("dlp", ["DLP", "защита от утечек", "предотвращение утечек данных", "data loss prevention"], ["cybersecurity"]),
    ("iam", ["IAM", "управление доступом", "identity and access management", "управление учетными записями",
             "PAM"], ["cybersecurity"]),
    ("isms", ["ISO 27001", "СМИБ", "система менеджмента информационной безопасности", "аудит ИБ",
              "аудит информационной безопасности", "security audit"], ["cybersecurity"]),
    ("pci_dss", ["PCI DSS", "безопасность платежных карт"], ["cybersecurity"]),
    ("personal_data", ["защита персональных данных", "персональные данные", "GDPR", "personal data protection",
                       "privacy", "дербес деректерді қорғау", "дербес деректер"], []),
    # ---------------------------------------------------------------- данные и ИИ
    ("ml", ["машинное обучение", "machine learning", "ML", "искусственный интеллект", "ИИ", "AI",
            "artificial intelligence", "data science", "дата сайенс", "машиналық оқыту", "жасанды интеллект"],
     ["deep_learning"]),
    ("deep_learning", ["глубокое обучение", "нейронные сети", "нейросети", "нейросеть", "нейронка",
                       "deep learning", "neural networks", "PyTorch", "TensorFlow", "нейрондық желілер"], ["ml"]),
    ("cv", ["компьютерное зрение", "машинное зрение", "computer vision", "распознавание изображений",
            "анализ изображений", "видеоаналитика", "детекция объектов", "object detection", "OpenCV",
            "компьютерлік көру"], ["deep_learning", "images"]),
    ("images", ["изображения", "снимки", "фото", "фотографии", "видео", "камеры", "видеонаблюдение", "images",
                "photos", "video", "cameras", "суреттер", "бейне", "камералар"], ["cv"]),
    ("nlp", ["NLP", "обработка естественного языка", "анализ текстов", "natural language processing",
             "text mining", "чат-бот", "chatbot", "классификация текстов"], ["llm", "ml"]),
    ("llm", ["LLM", "большие языковые модели", "large language models", "GPT", "генеративный ИИ",
             "generative AI", "RAG"], ["nlp", "ml"]),
    ("recsys", ["рекомендательные системы", "рекомендации", "recommender systems", "персонализация",
                "personalization"], ["ml"]),
    ("forecasting", ["прогнозирование временных рядов", "временные ряды", "time series",
                     "time series forecasting", "прогнозная модель"], ["demand_forecasting", "ml"]),
    ("demand_forecasting", ["прогнозирование спроса", "прогноз спроса", "прогноз продаж", "планирование спроса",
                            "demand forecasting", "demand planning", "сұранысты болжау"],
     ["forecasting", "inventory"]),
    ("scoring", ["кредитный скоринг", "скоринг", "скоринговая модель", "credit scoring",
                 "оценка кредитоспособности"], ["credit_risk", "ml"]),
    ("antifraud", ["антифрод", "противодействие мошенничеству", "fraud detection", "выявление мошенничества"],
     ["aml", "ml"]),
    ("mlops", ["MLOps", "вывод моделей в прод", "промышленная эксплуатация моделей", "model deployment"],
     ["ml", "devops"]),
    ("ab_testing", ["A/B-тестирование", "A/B тесты", "AB-тесты", "A/B testing", "сплит-тесты"],
     ["product_analytics"]),
    ("data_analytics", ["аналитика данных", "анализ данных", "data analytics", "data analysis", "аналитик данных",
                        "деректерді талдау", "деректер аналитикасы"], ["bi", "sql"]),
    ("data_engineering", ["инженерия данных", "инженер данных", "data engineering", "ETL", "ELT",
                          "пайплайны данных", "data pipelines", "Airflow", "Apache Spark", "Spark", "Kafka",
                          "потоковая обработка"], ["dwh"]),
    ("dwh", ["хранилище данных", "DWH", "data warehouse", "озеро данных", "data lake", "витрины данных",
             "ClickHouse"], ["data_engineering", "bi"]),
    ("bi", ["BI", "бизнес-аналитика", "business intelligence", "Power BI", "Tableau", "дашборды", "dashboards",
            "визуализация данных", "управленческая отчетность"], ["data_analytics"]),
    ("sql", ["SQL", "PostgreSQL", "базы данных", "databases", "СУБД"], []),
    ("data_governance", ["data governance", "управление данными", "качество данных", "каталог данных",
                         "data quality", "НСИ", "управление НСИ", "мастер-данные", "MDM"], ["dwh"]),
    ("python", ["Python", "питон", "pandas", "scikit-learn"], []),
    # ---------------------------------------------------------------- разработка и инфраструктура
    ("software_dev", ["разработка ПО", "разработка программного обеспечения", "software development",
                      "программирование", "программист", "разработчик", "developer", "backend", "бэкенд",
                      "бағдарламалық қамтамасыз етуді әзірлеу", "бағдарламашы"], ["architecture"]),
    ("architecture", ["архитектура ПО", "системный дизайн", "system design", "software architecture",
                      "микросервисы", "микросервисная архитектура", "microservices", "highload",
                      "высоконагруженные системы"], ["software_dev"]),
    ("mobile_dev", ["мобильная разработка", "mobile development", "iOS", "Android", "Kotlin", "Swift",
                    "Flutter"], ["mobile_apps"]),
    ("integration", ["интеграция систем", "системная интеграция", "интеграционная шина", "API", "REST API",
                     "ESB"], []),
    ("devops", ["DevOps", "CI/CD", "непрерывная интеграция", "автоматизация развертывания", "SRE", "GitLab"],
     ["cloud", "containers"]),
    ("containers", ["контейнеры", "контейнеризация", "Docker", "Kubernetes", "k8s", "оркестрация контейнеров",
                    "containers"], ["devops"]),
    ("cloud", ["облако", "облачные технологии", "облачные решения", "облачная миграция", "cloud", "AWS",
               "Azure", "Google Cloud", "бұлттық технологиялар"], ["devops"]),
    ("iac", ["Terraform", "Ansible", "инфраструктура как код", "infrastructure as code", "IaC"],
     ["devops", "cloud"]),
    ("observability", ["мониторинг инфраструктуры", "Prometheus", "Grafana", "алертинг", "observability"],
     ["devops"]),
    ("linux", ["Linux", "администрирование серверов", "системное администрирование", "sysadmin"], []),
    # ---------------------------------------------------------------- продукт, проекты, процессы
    ("product_mgmt", ["управление продуктом", "продакт-менеджер", "продакт менеджер", "продуктовый менеджер",
                      "product manager", "product management", "product owner", "CPO", "владелец продукта",
                      "өнімді басқару", "өнім менеджері"], ["product_discovery", "launch"]),
    ("product_discovery", ["product discovery", "CJM", "customer journey", "Jobs To Be Done", "JTBD",
                           "исследование клиентов", "custdev", "кастдев"], ["ux"]),
    ("ux", ["UX", "UX-исследования", "UI/UX", "пользовательский опыт", "user experience", "юзабилити",
            "usability", "Figma", "дизайн интерфейсов", "редизайн"], ["product_discovery"]),
    ("launch", ["запуск MVP", "MVP", "запуск продукта", "вывод на рынок", "запуск", "launch", "go-to-market",
                "іске қосу"], ["product_mgmt"]),
    ("product_analytics", ["продуктовая аналитика", "product analytics", "юнит-экономика", "unit economics",
                           "метрики продукта", "retention", "удержание пользователей"], ["product_mgmt"]),
    ("mobile_apps", ["мобильные приложения", "мобильное приложение", "mobile app", "mobile apps",
                     "mobile application", "мобильді қосымша"], ["mobile_dev", "mobile_banking"]),
    ("mobile_banking", ["мобильный банкинг", "мобильный банк", "интернет-банкинг", "mobile banking",
                        "online banking", "digital banking", "цифровой банк", "банковское приложение",
                        "мобильді банк"], ["mobile_apps", "fintech"]),
    ("fintech", ["финтех", "fintech", "финансовые технологии", "платежные системы", "payments", "платежи",
                 "open banking", "необанк"], ["ind_finance", "mobile_banking"]),
    ("project_mgmt", ["управление проектами", "руководитель проектов", "project management", "project manager",
                      "PMP", "PRINCE2", "MS Project", "жобаларды басқару", "жоба менеджері"], ["pmo", "agile"]),
    ("pmo", ["проектный офис", "PMO", "управление портфелем проектов", "portfolio management",
             "программа проектов"], ["project_mgmt"]),
    ("agile", ["Agile", "Scrum", "Kanban", "SAFe", "agile-трансформация", "гибкие методологии", "скрам"],
     ["project_mgmt"]),
    ("transformation", ["управление изменениями", "change management", "цифровая трансформация",
                        "digital transformation", "цифровизация", "цифрлық трансформация"], []),
    ("erp", ["ERP", "внедрение ERP", "ERP-системы", "SAP", "SAP S/4HANA", "1С", "1С:ERP", "учетные системы",
             "Oracle EBS"], ["bpm"]),
    ("bpm", ["бизнес-процессы", "моделирование бизнес-процессов", "BPMN", "реинжиниринг процессов",
             "оптимизация процессов", "business process", "бизнес-анализ", "бизнес-аналитик",
             "business analysis"], ["erp"]),
    ("procurement", ["закупки", "автоматизация закупок", "госзакупки", "государственные закупки", "procurement",
                     "тендеры", "мемлекеттік сатып алу"], []),
    # ---------------------------------------------------------------- финансы
    ("finance", ["финансовый анализ", "финансы", "финансовый директор", "CFO", "financial analysis",
                 "corporate finance", "бюджетирование", "budgeting", "управленческий учет", "қаржылық талдау"],
     ["fin_modeling"]),
    ("fin_modeling", ["финансовое моделирование", "финансовая модель", "financial modeling", "оценка бизнеса",
                      "valuation", "инвестиционный анализ", "оценка инвестиционных проектов"],
     ["finance", "mna"]),
    ("mna", ["M&A", "слияния и поглощения", "mergers and acquisitions", "сделки M&A", "due diligence"],
     ["fin_modeling"]),
    ("ifrs", ["МСФО", "IFRS", "международные стандарты финансовой отчетности", "финансовая отчетность", "ХҚЕС"],
     ["finance", "audit"]),
    ("audit", ["внутренний аудит", "финансовый аудит", "internal audit", "внутренний контроль"], ["ifrs"]),
    ("credit_risk", ["кредитный риск", "кредитные риски", "credit risk", "риск-менеджмент", "управление рисками",
                     "risk management", "Базель III", "Basel", "стресс-тестирование", "тәуекелдерді басқару"],
     ["scoring"]),
    ("aml", ["AML/KYC", "AML", "KYC", "ПОД/ФТ", "финансовый мониторинг", "противодействие отмыванию денег",
             "anti-money laundering"], ["compliance", "antifraud"]),
    ("liquidity", ["управление ликвидностью", "ликвидность", "ALM", "казначейство", "treasury"], ["credit_risk"]),
    # ---------------------------------------------------------------- отрасли
    ("ind_finance", ["финансы и банки", "банк", "банки", "банковский сектор", "банкинг", "banking", "bank",
                     "финансовый сектор", "страхование", "insurance", "БВУ", "банк второго уровня", "қаржы",
                     "қаржы секторы"], ["fintech"]),
    ("ind_oil_gas", ["нефть и газ", "нефтегаз", "нефтегазовый", "нефтегазовая отрасль", "нефть", "газ",
                     "нефтедобыча", "oil and gas", "oil", "petroleum", "upstream", "мұнай", "мұнай-газ",
                     "мұнай және газ"], []),
    ("ind_energy", ["энергетика", "электроэнергетика", "энергокомпания", "энергосистема", "электросетевая компания",
                    "energy", "power industry", "utilities", "электр энергетикасы"], []),
    ("ind_mining", ["горнодобыча", "горнодобывающая отрасль", "горная промышленность", "металлургия", "рудник",
                    "карьер", "mining", "metals", "metallurgy", "тау-кен", "тау-кен өндірісі"], []),
    ("ind_manufacturing", ["промышленность", "производство", "завод", "фабрика", "manufacturing", "factory",
                           "өндіріс", "өнеркәсіп", "зауыт"], []),
    ("ind_telecom", ["телеком", "телекоммуникации", "оператор связи", "телеком-оператор", "услуги связи",
                     "telecom", "telecommunications", "ИТ-компания", "IT-компания", "байланыс"], []),
    ("ind_gov", ["госсектор", "государственный сектор", "госорган", "государственный орган", "госуправление",
                 "government", "public sector", "акимат", "министерство", "мемлекеттік сектор",
                 "мемлекеттік орган"], []),
    ("ind_health", ["здравоохранение", "медицина", "клиника", "больница", "healthcare", "medical", "hospital",
                    "денсаулық сақтау", "аурухана"], []),
    ("ind_education", ["образование", "университет", "вуз", "школа", "колледж", "education", "university",
                       "edtech", "білім беру", "мектеп"], []),
    ("ind_retail", ["ритейл", "розница", "розничная торговля", "торговая сеть", "магазины", "e-commerce",
                    "электронная коммерция", "маркетплейс", "retail", "marketplace", "бөлшек сауда"], []),
    ("ind_logistics", ["логистика", "транспорт", "перевозки", "logistics", "transportation", "freight", "көлік"], []),
    ("ind_agro", ["сельское хозяйство", "агросектор", "агро", "агробизнес", "агрохолдинг", "фермерство",
                  "agriculture", "farming", "ауыл шаруашылығы", "агроөнеркәсіп"], []),
    ("ind_construction", ["строительство", "девелопмент", "стройка", "строительная компания", "construction",
                          "real estate", "құрылыс"], []),
    # ---------------------------------------------------------------- нефтегаз
    ("field_dev", ["разработка месторождений", "разработка нефтяных месторождений", "доразработка месторождений",
                   "месторождение", "месторождения", "field development", "reservoir engineering", "кен орны",
                   "кен орындары", "кен орнын игеру", "кен орындарын игеру"],
     ["drilling", "reservoir_modeling"]),
    ("drilling", ["бурение", "бурение скважин", "буровые работы", "скважины", "горизонтальные скважины",
                  "drilling", "well drilling", "wells", "бұрғылау", "ұңғыма", "ұңғымалар", "ұңғыма бұрғылау"],
     ["field_dev"]),
    ("reservoir_modeling", ["геологическое моделирование", "гидродинамическое моделирование", "геологическая модель",
                            "Petrel", "reservoir modeling", "geological modeling", "подсчет запасов",
                            "запасы углеводородов", "геология"], ["field_dev"]),
    ("eor", ["повышение нефтеотдачи", "МУН", "EOR", "enhanced oil recovery", "ГРП", "гидроразрыв пласта",
             "интенсификация добычи", "hydraulic fracturing", "fracking", "добыча нефти", "мұнай өндіру"],
     ["field_dev"]),
    ("seismic", ["сейсморазведка", "геофизика", "промысловая геофизика", "seismic", "geophysics",
                 "геологоразведка", "exploration", "барлау"], ["reservoir_modeling"]),
    ("pipelines", ["трубопроводный транспорт", "трубопроводы", "магистральные трубопроводы", "pipelines",
                   "транспорт нефти", "құбыр"], []),
    # ---------------------------------------------------------------- энергетика
    ("renewables", ["возобновляемая энергетика", "ВИЭ", "возобновляемые источники энергии", "renewable energy",
                    "renewables", "солнечная энергетика", "солнечная электростанция", "СЭС", "ветроэнергетика",
                    "ветропарк", "ВЭС", "solar", "wind power", "жаңартылатын энергия көздері",
                    "күн энергетикасы", "жел энергетикасы"], ["storage"]),
    ("storage", ["накопители энергии", "системы накопления энергии", "energy storage", "аккумуляторы", "BESS"],
     ["renewables"]),
    ("grid", ["подстанции", "трансформаторы", "электрические сети", "электросети", "линии электропередачи", "ЛЭП",
              "substations", "transformers", "power grid", "распределительные сети", "қосалқы станциялар"],
     ["relay", "smart_grid"]),
    ("relay", ["релейная защита", "релейная защита и автоматика", "РЗА", "relay protection",
               "противоаварийная автоматика"], ["grid"]),
    ("smart_grid", ["smart grid", "умные сети", "интеллектуальные сети", "АСКУЭ", "интеллектуальный учет",
                    "smart metering", "умные счетчики"], ["grid"]),
    ("energy_efficiency", ["энергоаудит", "энергоэффективность", "энергосбережение", "energy audit",
                           "energy efficiency", "энергия үнемдеу"], []),
    ("dispatch", ["диспетчеризация", "диспетчеризация энергосистем", "диспетчерское управление", "dispatching"],
     ["scada"]),
    # ---------------------------------------------------------------- автоматизация и IoT
    ("scada", ["SCADA", "АСУ ТП", "автоматизированные системы управления технологическим процессом", "ПЛК",
               "PLC", "контроллеры", "промышленная автоматизация", "industrial automation", "DCS", "OPC UA",
               "өнеркәсіптік автоматтандыру"], ["iiot", "dispatch"]),
    ("iiot", ["IIoT", "IoT", "промышленный интернет вещей", "интернет вещей", "industrial IoT",
              "internet of things", "Industry 4.0", "Индустрия 4.0", "заттар интернеті"], ["sensors", "scada"]),
    ("sensors", ["датчики", "сенсоры", "телеметрия", "датчики и телеметрия", "sensors", "telemetry",
                 "сбор данных с оборудования", "датчиктер", "сенсорлар"], ["iiot"]),
    ("pdm", ["предиктивное обслуживание", "предиктивная аналитика оборудования", "прогнозирование отказов",
             "прогнозирование отказов оборудования", "предсказание поломок", "обслуживание по состоянию",
             "predictive maintenance", "condition monitoring", "мониторинг состояния оборудования",
             "болжамды техникалық қызмет көрсету"], ["sensors", "iiot", "forecasting"]),
    ("digital_twin", ["цифровой двойник", "digital twin", "цифровая модель процесса", "цифрлық егіз"],
     ["iiot", "scada"]),
    ("mes", ["MES", "система управления производством", "manufacturing execution system",
             "цифровизация производства"], ["iiot"]),
    ("production_line", ["производственная линия", "конвейер", "поточная линия", "технологическая линия",
                         "сборочная линия", "assembly line", "production line", "өндірістік желі",
                         "конвейерлік желі"], ["mes"]),
    ("quality", ["контроль качества", "дефекты", "дефект", "брак", "бракованная продукция", "выявление дефектов",
                 "детекция дефектов", "обнаружение дефектов", "quality control", "quality inspection", "defects",
                 "defect detection", "ОТК", "сапа бақылауы", "ақау", "ақаулар"], ["cv"]),
    # ---------------------------------------------------------------- горное дело
    ("mine_planning", ["планирование горных работ", "горное планирование", "mine planning", "Micromine",
                       "Datamine", "открытые горные работы", "подземная добыча", "горные работы", "маркшейдерия",
                       "геотехника"], ["blasting"]),
    ("mineral_processing", ["обогащение руд", "обогатительная фабрика", "обогащение", "mineral processing",
                            "флотация", "байыту"], []),
    ("blasting", ["буровзрывные работы", "БВР", "взрывные работы", "drilling and blasting", "blasting"],
     ["mine_planning"]),
    ("industrial_safety", ["промышленная безопасность", "охрана труда", "техника безопасности", "HSE",
                           "industrial safety", "occupational safety", "өнеркәсіптік қауіпсіздік",
                           "еңбекті қорғау"], []),
    # ---------------------------------------------------------------- логистика
    ("scm", ["управление цепочками поставок", "цепочки поставок", "цепь поставок", "SCM", "supply chain",
             "supply chain management", "S&OP", "снабжение", "жеткізу тізбегі"], ["inventory"]),
    ("warehouse", ["складская логистика", "склад", "склады", "WMS", "распределительный центр", "warehouse",
                   "warehousing", "қойма"], ["inventory"]),
    ("inventory", ["управление запасами", "складские запасы", "товарные запасы", "складские остатки",
                   "inventory management", "пополнение запасов"], ["warehouse", "demand_forecasting"]),
    ("routing", ["оптимизация маршрутов", "маршрутизация", "TMS", "route optimization", "последняя миля",
                 "last mile", "доставка"], ["warehouse"]),
    ("customs", ["таможенное оформление", "таможня", "ВЭД", "customs", "кеден"], ["multimodal"]),
    ("multimodal", ["мультимодальные перевозки", "контейнерные перевозки", "транзит", "multimodal transport",
                    "железнодорожные перевозки"], ["scm"]),
    # ---------------------------------------------------------------- маркетинг
    ("marketing", ["маркетинг", "marketing", "директор по маркетингу", "CMO", "маркетинговая стратегия"],
     ["digital_marketing", "brand"]),
    ("digital_marketing", ["digital-маркетинг", "интернет-маркетинг", "performance-маркетинг",
                           "performance marketing", "таргетированная реклама", "контекстная реклама", "SEO", "SMM",
                           "соцсети", "social media", "контент-маркетинг", "email-маркетинг"], ["marketing"]),
    ("crm_loyalty", ["CRM-маркетинг", "CRM", "программы лояльности", "лояльность клиентов", "loyalty program",
                     "удержание клиентов", "customer retention"], ["marketing"]),
    ("brand", ["бренд", "брендинг", "ребрендинг", "бренд-стратегия", "branding", "brand strategy",
               "позиционирование"], ["marketing"]),
    ("market_research", ["исследования рынка", "маркетинговые исследования", "market research",
                         "маркетинговая аналитика", "сегментация клиентов"], ["marketing"]),
    # ---------------------------------------------------------------- право
    ("legal", ["юриспруденция", "юрист", "юридическое сопровождение", "право", "lawyer", "legal",
               "legal counsel", "заңгер", "құқық"], ["corporate_law", "compliance"]),
    ("corporate_law", ["корпоративное право", "corporate law", "договорная работа", "договоры", "contracts",
                       "реорганизация компаний", "антимонопольное право", "competition law"], ["legal"]),
    ("compliance", ["комплаенс", "compliance", "соответствие требованиям регуляторов", "регуляторные требования",
                    "комплаенс-офицер"], ["legal", "aml"]),
    ("it_law", ["IT-право", "интеллектуальная собственность", "intellectual property", "IT law",
                "лицензирование ПО", "авторское право"], ["legal", "personal_data"]),
    ("subsoil", ["недропользование", "контракты на недропользование", "subsoil use", "лицензии на недра",
                 "жер қойнауын пайдалану"], ["legal"]),
    # ---------------------------------------------------------------- HR
    ("hr", ["управление персоналом", "HR", "human resources", "кадры", "HR-директор", "персонал",
            "персоналды басқару", "кадрлар"], ["recruiting", "talent_assessment"]),
    ("recruiting", ["подбор персонала", "рекрутинг", "найм", "recruiting", "hiring", "talent acquisition",
                    "employer branding", "HR-бренд", "қызметкерлерді іріктеу"], ["hr"]),
    ("talent_assessment", ["оценка персонала", "ассессмент", "assessment center", "модели компетенций",
                           "компетенции сотрудников", "talent assessment", "performance review"], ["hr"]),
    ("learning", ["корпоративное обучение", "обучение сотрудников", "развитие персонала",
                  "корпоративный университет", "training", "learning and development", "L&D",
                  "адаптация сотрудников", "онбординг", "onboarding"], ["hr", "elearning"]),
    ("hr_analytics", ["HR-аналитика", "people analytics", "HR analytics", "текучесть персонала",
                      "HR-автоматизация"], ["hr"]),
    ("compensation", ["система мотивации", "мотивация персонала", "грейдирование", "компенсации и льготы",
                      "compensation and benefits", "C&B", "KPI"], ["hr"]),
    ("org_dev", ["организационное развитие", "organizational development", "оргструктура",
                 "корпоративная культура"], ["hr"]),
    # ---------------------------------------------------------------- медицина
    ("med_is", ["медицинские информационные системы", "МИС", "электронная медицинская карта", "EHR", "EMR",
                "HL7", "FHIR", "HL7/FHIR", "цифровое здравоохранение", "digital health",
                "медициналық ақпараттық жүйелер"], ["telemedicine"]),
    ("telemedicine", ["телемедицина", "telemedicine", "дистанционные консультации", "онлайн-консультации врачей"],
     ["med_is"]),
    ("clinical_research", ["клинические исследования", "clinical trials", "clinical research",
                           "доказательная медицина", "evidence-based medicine", "медицинская статистика",
                           "биостатистика"], []),
    ("ai_medicine", ["ИИ в медицине", "AI in healthcare", "анализ медицинских изображений", "рентген",
                     "радиология"], ["ml", "cv"]),
    ("health_insurance", ["ОСМС", "обязательное социальное медицинское страхование", "медицинское страхование",
                          "health insurance", "МӘМС"], []),
    ("clinic_mgmt", ["управление клиникой", "менеджмент в здравоохранении", "организация здравоохранения",
                     "маршрут пациента", "healthcare management"], ["med_is"]),
    # ---------------------------------------------------------------- образование
    ("elearning", ["e-learning", "онлайн-обучение", "дистанционное обучение", "электронное обучение", "LMS",
                   "Moodle", "online learning", "смешанное обучение", "қашықтықтан оқыту", "онлайн оқыту"],
     ["learning"]),
    ("curriculum", ["дизайн образовательных программ", "образовательные программы", "учебные программы",
                    "методология обучения", "instructional design", "curriculum design", "методист",
                    "білім беру бағдарламалары"], ["elearning"]),
    ("accreditation", ["аккредитация программ", "аккредитация", "оценка качества обучения", "accreditation"],
     ["curriculum"]),
    ("gamification", ["геймификация", "геймификация обучения", "gamification"], ["elearning"]),
    ("stem_edu", ["STEM", "STEM-образование", "естественно-научное образование"], ["curriculum"]),
    # ---------------------------------------------------------------- агро
    ("precision_farming", ["точное земледелие", "precision farming", "precision agriculture",
                           "цифровое сельское хозяйство", "агротехнологии", "agritech", "агротех",
                           "дәл егіншілік"], ["gis", "drones"]),
    ("gis", ["ГИС", "геоинформационные системы", "GIS", "дистанционное зондирование", "спутниковые снимки",
             "remote sensing", "ArcGIS", "QGIS", "геоақпараттық жүйелер"], ["precision_farming"]),
    ("drones", ["агродроны", "дроны", "беспилотники", "БПЛА", "drones", "UAV", "дрондар",
                "ұшқышсыз ұшу аппараттары"], ["precision_farming"]),
    ("crop", ["растениеводство", "агрономия", "агроном", "урожайность", "мониторинг посевов", "агрохимия",
              "удобрения", "crop production", "agronomy", "өсімдік шаруашылығы", "егіншілік"], ["precision_farming"]),
    ("irrigation", ["орошение", "капельное орошение", "мелиорация", "ирригация", "irrigation", "суару"], ["crop"]),
    ("livestock", ["животноводство", "скотоводство", "livestock", "мал шаруашылығы"], []),
    # ---------------------------------------------------------------- строительство
    ("bim", ["BIM", "информационное моделирование зданий", "building information modeling", "Revit",
             "цифровое проектирование"], ["design_eng"]),
    ("design_eng", ["проектирование", "проектная документация", "AutoCAD", "инженерное проектирование",
                    "design engineering", "главный инженер проекта", "ГИП", "жобалау"], ["bim"]),
    ("construction_control", ["технический надзор", "строительный контроль", "технадзор", "авторский надзор",
                              "construction supervision", "экспертиза проектов", "техникалық қадағалау"],
     ["construction_mgmt"]),
    ("cost_estimation", ["сметное дело", "сметы", "смета", "сметная стоимость", "cost estimation",
                         "ценообразование в строительстве"], ["construction_mgmt"]),
    ("construction_mgmt", ["управление строительством", "construction management", "генподряд",
                           "ввод объектов в эксплуатацию", "құрылысты басқару"], ["construction_control"]),
    ("ppp", ["ГЧП", "государственно-частное партнерство", "PPP", "public-private partnership", "концессии",
             "МЖӘ", "мемлекеттік-жекешелік әріптестік"], ["public_policy"]),
    # ---------------------------------------------------------------- ESG и экология
    ("esg", ["ESG", "устойчивое развитие", "sustainability", "sustainable development", "ESG-стратегия",
             "корпоративная социальная ответственность", "тұрақты даму"], ["esg_reporting", "carbon"]),
    ("esg_reporting", ["ESG-отчетность", "ESG отчетность", "отчет об устойчивом развитии",
                       "отчетность по устойчивому развитию", "нефинансовая отчетность", "sustainability reporting",
                       "ESG reporting", "GRI", "TCFD", "ESG есептілігі"], ["esg"]),
    ("carbon", ["углеродный след", "декарбонизация", "выбросы парниковых газов", "парниковые газы",
                "carbon footprint", "decarbonization", "net zero", "углеродная нейтральность",
                "климатические риски", "climate risk", "көміртек ізі"], ["esg"]),
    ("ecology", ["экология", "охрана окружающей среды", "экологический аудит", "ОВОС",
                 "оценка воздействия на окружающую среду", "environmental protection", "environmental audit",
                 "EIA", "ISO 14001", "экологиялық аудит", "қоршаған ортаны қорғау"], ["esg"]),
    ("green_finance", ["зеленое финансирование", "зеленые облигации", "green finance", "green bonds",
                       "ответственное инвестирование", "жасыл қаржыландыру"], ["esg", "finance"]),
    # ---------------------------------------------------------------- госуправление
    ("egov", ["электронное правительство", "e-gov", "e-government", "цифровизация госуслуг",
              "государственные услуги", "госуслуги", "цифровое государство", "электрондық үкімет",
              "мемлекеттік қызметтер"], ["open_data"]),
    ("public_policy", ["государственное управление", "государственная политика", "регуляторная политика",
                       "public policy", "public administration", "стратегическое планирование",
                       "бюджетное планирование", "мемлекеттік басқару"], ["egov"]),
    ("open_data", ["открытые данные", "open data", "ашық деректер"], ["egov"]),
]

DEFAULT_GROUP_TITLES = {gid: terms[0] for gid, terms, _ in GROUPS}


@dataclass(frozen=True)
class Variant:
    group: str
    term: str                 # запись словаря как есть
    stems: tuple[str, ...]    # её основы


@dataclass
class ConceptMatch:
    groups: list[str]                     # одна или несколько групп на одном и том же месте запроса
    positions: frozenset[int]             # позиции основ запроса, которые покрыло понятие
    matched_terms: list[str] = field(default_factory=list)   # какие записи словаря совпали


class SynonymIndex:
    def __init__(self, groups=GROUPS):
        self.related: dict[str, list[str]] = {}
        self.variants: dict[str, list[Variant]] = {}
        self.by_stem: dict[str, list[Variant]] = defaultdict(list)
        self._words: set[str] = set()
        for gid, terms, related in groups:
            self.related[gid] = list(related)
            seen, vs = set(), []
            for term in terms:
                self._words.update(text_words(term))
                st = tuple(text_stems(term))
                if not st or st in seen:
                    continue
                seen.add(st)
                v = Variant(gid, term, st)
                vs.append(v)
                for s in set(st):
                    self.by_stem[s].append(v)
            self.variants[gid] = vs

    def title(self, gid: str) -> str:
        return DEFAULT_GROUP_TITLES.get(gid, gid)

    def vocabulary(self) -> set[str]:
        """Все слова словаря — для исправления опечаток."""
        return set(self._words)

    @staticmethod
    def _find(v_stems: tuple[str, ...], positions: dict[str, list[int]]) -> frozenset[int] | None:
        if any(s not in positions for s in v_stems):
            return None
        if len(v_stems) == 1:
            return frozenset([positions[v_stems[0]][0]])
        window = len(v_stems) + 1     # слова фразы рядом, порядок не важен (RU/KZ порядок слов разный)
        for p0 in positions[v_stems[0]]:
            span, ok = {p0}, True
            for s in v_stems[1:]:
                near = [p for p in positions[s] if abs(p - p0) <= window and p not in span]
                if not near:
                    ok = False
                    break
                span.add(near[0])
            if ok:
                return frozenset(span)
        return None

    def detect(self, query_stems: list[str]) -> list[ConceptMatch]:
        positions: dict[str, list[int]] = defaultdict(list)
        for i, s in enumerate(query_stems):
            positions[s].append(i)
        found: dict[tuple[str, frozenset[int]], list[str]] = {}
        for s in dict.fromkeys(query_stems):    # порядок слов запроса, а не set: результат детерминирован
            for v in self.by_stem.get(s, ()):
                span = self._find(v.stems, positions)
                if span is not None:
                    found.setdefault((v.group, span), []).append(v.term)

        # длинные совпадения важнее: «машинное обучение» не должно дать ещё и «обучение»
        ordered = sorted(found.items(), key=lambda kv: -len(kv[0][1]))
        accepted: list[tuple[str, frozenset[int], list[str]]] = []
        covered: set[int] = set()
        for (gid, span), terms in ordered:
            same_span = any(span == a[1] for a in accepted)
            if span & covered and not same_span:
                continue
            accepted.append((gid, span, terms))
            covered |= span

        # группы одной группы с разными span объединяем; разные группы на одном span — в одно понятие
        by_group: dict[str, tuple[set[int], list[str]]] = {}
        for gid, span, terms in accepted:
            pos, ts = by_group.setdefault(gid, (set(), []))
            pos |= span
            ts.extend(t for t in terms if t not in ts)
        by_span: dict[frozenset[int], ConceptMatch] = {}
        for gid, (pos, ts) in by_group.items():
            key = frozenset(pos)
            m = by_span.setdefault(key, ConceptMatch(groups=[], positions=key))
            m.groups.append(gid)
            m.matched_terms.extend(t for t in ts if t not in m.matched_terms)
        return sorted(by_span.values(), key=lambda m: min(m.positions))
