<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/public/wordmark-dark.png">
    <img alt="RelayQA" src="docs/public/wordmark-light.png" height="64">
  </picture>
</p>

<p align="center" dir="rtl"><b>أداة لإدارة الفحوصات تستضيفها على خادمك، والوكيل البرمجي فيها زميل في الفريق.</b></p>

<p align="center">
  <a href="https://github.com/Relay-JO/relayqa/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/Relay-JO/relayqa/actions/workflows/ci.yml/badge.svg"></a>
  <a href="https://github.com/Relay-JO/relayqa/releases/latest"><img alt="آخر نسخة" src="https://img.shields.io/github/v/release/Relay-JO/relayqa"></a>
  <a href="https://github.com/Relay-JO/relayqa"><img alt="النجوم" src="https://img.shields.io/github/stars/Relay-JO/relayqa"></a>
</p>

<p align="center" dir="rtl">
  <a href="https://relay-jo.github.io/relayqa/ar/">التوثيق</a> ·
  <a href="#التثبيت">التثبيت</a> ·
  <a href="https://relay-jo.github.io/relayqa/guide/agent">ربط وكيل</a> ·
  <a href="https://github.com/Relay-JO/relayqa/discussions">النقاشات</a> ·
  <a href="https://github.com/Relay-JO/relayqa/releases">النسخ</a> ·
  <a href="README.md">English</a>
</p>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/public/ar/screenshots/round-hero-dark.png">
  <img alt="جولة: ما فُحص، وما نجح، وفحوص كل باب، وما يحتاج انتباهاً" src="docs/public/ar/screenshots/round-hero-light.png">
</picture>

<div dir="rtl">

## ما هو RelayQA

يجمع RelayQA الفحوص التي يفحصها الشخص بعينيه، والجولات التي يُجريها على كل بناء، والتذاكر التي تفتحها تلك الجولات.
ويعمل فيه وكيل برمجي عضواً في الفريق: يكتب الفحوص من الكود، ويسجّل النتائج، ويصلح التذاكر، بالقواعد نفسها التي
للشخص. تشغّله على خادمك، وفيه كل مشاريع مؤسستك في مكان واحد.

من الفحص إلى صدور الإصدار:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/public/ar/diagrams/from-check-to-release-dark.png">
  <img alt="من الفحص إلى صدور الإصدار: المالك ينشئ الإصدار، وتُكتب الفحوص، وتبدأ جولة ويسجّل الفاحصون النتائج، والفشل يفتح تذكرة، والمالك يعطي الحكم" src="docs/public/ar/diagrams/from-check-to-release-light.png">
</picture>

من التذكرة إلى إغلاقها:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/public/ar/diagrams/from-ticket-to-close-dark.png">
  <img alt="من التذكرة إلى إغلاقها: تنتظر في مجمّع، ويأخذها مطوّر أو وكيل ويعلنها جاهزة مع الـcommit، ثم تغلقها إعادة فحص من فاحص أو تعيدها" src="docs/public/ar/diagrams/from-ticket-to-close-light.png">
</picture>

## متى يناسبك، ومتى لا

**يناسب:**

- فريقاً يفحص منتجه يدوياً، بناءً بعد بناء، ويريد أن يعرف ما فُحص، وما فشل، وما أُصلح؛
- مطوّراً أو صاحب منتج يعمل مع Claude Code أو Codex أو وكيل آخر يتكلم MCP؛
- مؤسسة تُبقي بيانات فحصها على أجهزتها.

**أداة من نوع آخر تخدم أكثر:**

- الاختبارات الآلية في الكود: يتولاها مشغّل اختبارات وCI؛
- قائمة عمل الفريق كلها وتخطيطها: يتولاها متتبّع مهام؛ وتذاكر RelayQA هي التي يفتحها الفحص؛
- خدمة مستضافة بلا خادم تشغّله.

## المكتبة

*كل فحوص المشروع، في شجرة واحدة.*

- [أبواب وفروع وفروع فرعية](https://relay-jo.github.io/relayqa/guide/project-owner#the-library) تحمل الفحوص؛ وبادئة
  أرقام الباب ترقّمها (`CRT-001`).
- [الفحص](https://relay-jo.github.io/relayqa/guide/project-owner#the-library) خطوة واحدة أو سيناريو من خطوات، لكل
  منها ماذا تفعل وما المتوقَّع. والنص الذي يتغيّر يحفظ نسخة فحص جديدة.
- [الوكيل يكتب الفحوص من الكود](https://relay-jo.github.io/relayqa/guide/agent#the-plugin)، مسوداتٍ تقبلها أو
  ترفضها.

## الجولة

*مرور واحد على الفحوص، على بناء واحد وبيئة واحدة.*

- [ابدأ الجولات](https://relay-jo.github.io/relayqa/guide/project-owner#releases-and-rounds) لإصدار، جولة لكل بيئة،
  ووزّع كل جولة أجزاءً.
- [يأخذ الفاحصون الأجزاء](https://relay-jo.github.io/relayqa/guide/tester#take-a-part)
  و[يسجّلون نتيجة](https://relay-jo.github.io/relayqa/guide/tester#record-a-result) لكل فحص: نجح، أو فشل، أو ملاحظة،
  أو لا ينطبق، أو غير واضح، أو محجوب.
- [تقرير الجولة](https://relay-jo.github.io/relayqa/guide/project-owner#releases-and-rounds) يعرض ما وجدته، وما أُصلح
  أو تراجع مقارنة بالجولة التي قبلها.

## التذاكر والمجمّعات

*الفشل يفتح تذكرة؛ والتذكرة تعود إلى فاحصها ليعيد الفحص.*

- [تذكرة الفشل](https://relay-jo.github.io/relayqa/guide/tester#a-fail-s-ticket) تُفتح وحدها، ومعها خطوات إعادة
  الإنتاج وأولوية تولد من خطورتها.
- [العمل الذي لا يحمله أحد ينتظر في مجمّع](https://relay-jo.github.io/relayqa/ar/guide/how-the-tool-works#pool)،
  وشخص واحد مسؤول عنه.
- [المطوّر يعلنها جاهزة مع الـcommit](https://relay-jo.github.io/relayqa/ar/guide/how-the-tool-works#ticket)؛
  و[إعادة الفحص](https://relay-jo.github.io/relayqa/guide/tester#the-retest) تغلقها أو تعيد فتحها.

## التقارير

*ما وجدته كل جولة، وكيف تتحرك جودة المشروع.*

- [تقرير الجولة](https://relay-jo.github.io/relayqa/guide/project-owner#releases-and-rounds) يعرض ما فشل فيها،
  وفحوصها المحجوبة، وتذاكرها، و«قارن» يضع جولتين جنباً إلى جنب.
- [التقارير](https://relay-jo.github.io/relayqa/guide/project-owner#reports) تقرأ تاريخ المشروع: الجودة، وتدفّق
  التذاكر، وثبات الفحوص، والنقاط الساخنة، والفريق. ويُنزَّل التقرير ملفَّ Excel.

## وكيل في الفريق

*Claude Code أو Codex أو وكيل MCP آخر، يربطه أسطر تنسخها مرة واحدة.*

- [الوكيل عضو](https://relay-jo.github.io/relayqa/guide/agent#what-an-agent-may-do) باسمه هو، بالأدوار التي يحملها
  صاحبه. لا يعطي حكم منتج أبداً؛ وبدور الفاحص، يستطيع حكمه في إعادة الفحص أن يغلق تذكرة.
- [«ربط وكيل»](https://relay-jo.github.io/relayqa/guide/agent#create-the-agent-and-its-token) يعطيك الأسطر لجهازه،
  ومعها رمزه وعنوان الأداة.
- [`/qa-checks` و`/qa-fix`](https://relay-jo.github.io/relayqa/guide/agent#the-plugin) يكتبان الفحوص من الكود،
  ويصلحان التذاكر التي تنتظره.

## مشاريعي

*كل منتج تفحصه، وما ينتظرك في كل منها.*

- [المشروع](https://relay-jo.github.io/relayqa/guide/install#the-first-project) منتج واحد، له أعضاؤه وبيئاته
  ومكتبته.
- [«مهامي»](https://relay-jo.github.io/relayqa/guide/tester#my-tasks) تجمع عملك من كل مشروع في قائمة واحدة.
- [«غير متاح»](https://relay-jo.github.io/relayqa/ar/guide/how-the-tool-works#pool) يفتح طابورك لزملائك أثناء غيابك.

## التثبيت

مع تشغيل Docker، يثبّت سطر واحد آخر نسخة من الأداة ويفتحها على <http://127.0.0.1:8765>.

على macOS وLinux:

<div dir="ltr">

```bash
curl -fsSL https://raw.githubusercontent.com/Relay-JO/relayqa/main/install.sh | sh
```

</div>

على Windows، في PowerShell:

<div dir="ltr">

```powershell
irm https://raw.githubusercontent.com/Relay-JO/relayqa/main/install.ps1 | iex
```

</div>

[التثبيت وأول مشروع](https://relay-jo.github.io/relayqa/guide/install) يشرح رمز الإعداد، والإعدادات، وأول مشروع.

## جولتك الأولى في ثلاث خطوات

1. **أنشئ مشروعاً.** في «مشاريعي»، اضغط «مشروع جديد»، ثم أضف بيئة في «إعدادات المشروع».
2. **اكتب الفحوص.** افتح «المكتبة»، وأضف باباً وفحوصه، أو اطلب من وكيلك: `/qa-checks the cart`.
3. **ابدأ جولة وسجّل.** في «الإصدارات»، اضغط «بدء جولات»؛ افتح فحصاً، واضغط «خُذه» واحفظ نتيجته. الفشل يفتح تذكرة.

[البدء السريع](https://relay-jo.github.io/relayqa/ar/guide/quickstart) يمشي معك كل خطوة، ومعها ما يجب أن تراه.

## اربط وكيلك

الإضافة تعطي Claude Code وCodex اتصال MCP ومهارتين:

- `/qa-checks` تكتب فحوص شاشة واحدة أو جزء واحد من الخادم أو مسار واحد من كودك، وتعرض عليك المسودة، وتُنشئها حين
  توافق.
- `/qa-fix` تُصلح التذاكر التي تنتظر المطوّر، وتعلّم كل واحدة جاهزة مع الـ commit الخاص بها.

**1. أنشئ الوكيل ورمزه.** في الأداة: قائمتك › «حسابي» › «وكلائي» › «وكيل جديد». رمزه يظهر كاملاً مرة واحدة. تحت
القائمة، «ربط وكيل» يعطيك أسطر جهازك: شغّلها في طرفية، ثم افتح طرفية جديدة. وفي «الأعضاء والوكلاء» في المشروع، اضغط
«أضف وكيلي» واختر أدواره.

**2. ثبّت الإضافة** في طرفية: محادثة إضافة VS Code ليس فيها `/plugin`.

```bash
# Claude Code
claude plugin marketplace add Relay-JO/relayqa
claude plugin install relayqa-mcp@relayjo-plugins

# Codex
codex plugin marketplace add Relay-JO/relayqa
codex plugin add relayqa-mcp@relayjo-plugins
```

أي وكيل آخر يتكلم MCP: «ربط وكيل» › «وكيل آخر» يعطيك العنوان والترويسة.

**3. تحقّق من الاتصال.** في Claude Code، يعرض `claude mcp list` سطر `plugin:relayqa-mcp:qa-tools`:

| ينتهي بـ | ماذا تفعل |
|---|---|
| `✓ Connected` | تابع |
| `TOKEN_INVALID` (HTTP 401) | الرمز خطأ أو غير موضوع: شغّل أسطر «ربط وكيل» مرة أخرى، ثم افتح طرفية جديدة |
| `ECONNREFUSED` | الأداة لا تجيب على ذلك العنوان: شغّلها، أو راجع `RELAYQA_URL` |

Codex يسرد الخادم (`codex mcp list`) دون أن يناديه. وفي الوكيلين، آخر تحقّق جلسة جديدة: اسأل «ما الذي ينتظرني في
RelayQA؟». ينادي الوكيل `my_tasks` ويعرض سطر ملخّصه: الرمز والعنوان والأداة كلها أجابت.

[ربط وكيل](https://relay-jo.github.io/relayqa/guide/agent) يشرح ما يحق للوكيل أن يفعله؛
[README الإضافة](plugin/README.md) يشرح كيف تحدّثها.

## التوثيق

| أريد أن… | ابدأ من هنا |
|---|---|
| أصل إلى أول نتيجة | [البدء السريع](https://relay-jo.github.io/relayqa/ar/guide/quickstart) |
| أتعلم الدورة كلها على مشروع حقيقي | [الدرس التطبيقي](https://relay-jo.github.io/relayqa/ar/guide/tutorial) |
| أثبّت الأداة | [التثبيت وأول مشروع](https://relay-jo.github.io/relayqa/guide/install) (بالإنجليزية) |
| أسجّل النتائج وأعيد الفحص | [دليل الفاحص](https://relay-jo.github.io/relayqa/guide/tester) (بالإنجليزية) |
| أجهّز مشروعاً وجولاته وفريقه | [دليل مالك المشروع](https://relay-jo.github.io/relayqa/guide/project-owner) (بالإنجليزية) |
| أربط وكيلاً برمجياً | [ربط وكيل](https://relay-jo.github.io/relayqa/guide/agent) (بالإنجليزية) |
| أفهم الأدوار والجولات والتذاكر والمجمّعات | [كيف تعمل الأداة](https://relay-jo.github.io/relayqa/ar/guide/how-the-tool-works) |
| آخذ نسخة احتياطية، أو أحدّث الأداة، أو أفتحها على شبكتي | [تشغيل الأداة](https://relay-jo.github.io/relayqa/guide/run-the-tool) (بالإنجليزية) |
| أنادي الأداة من وكيل أو سكربت | [أدوات MCP](https://relay-jo.github.io/relayqa/reference/mcp-tools) · [REST](https://relay-jo.github.io/relayqa/reference/rest) (بالإنجليزية) |

## البنية

<div dir="ltr">

```
  Browser (the UI)              Coding agent
        │                            │
        │ REST /api                  │ MCP /mcp, agent token
        ▼                            ▼
  ┌──────────────────────────────────────────┐
  │ Server: one process, the same commands   │
  │ and rules behind both entries            │
  └──────────────────────────────────────────┘
                     │
                     ▼
               PostgreSQL 18
```

</div>

| الطبقة | التقنية |
|---|---|
| الواجهة | React 19 وTypeScript وVite؛ بالإنجليزية والعربية |
| الخادم | Python 3.14 وFastAPI وSQLAlchemy وAlembic؛ نظام واحد مقسّم إلى وحدات (modular monolith) |
| مدخل الوكيل | خادم MCP داخل خادم الأداة، على `/mcp` |
| قاعدة البيانات | PostgreSQL 18، قاعدة واحدة لكل المشاريع |
| التثبيت | صورة Docker واحدة وملف compose |

القرارات المقفلة في [`docs/adr/`](docs/adr/)، وتعرض [خريطة الخادم](docs/server-map.md) (بالإنجليزية) كل وحدة من وحدات
الخادم وجداولها.

## التطوير

الإعداد، والقواعد التي يحافظ عليها كل تغيير، وكيف يُكتب الـcommit، في [CONTRIBUTING.md](CONTRIBUTING.md)؛ وكيف
تُرتَّب الاختبارات وكيف يُكتب اختبار، في [قسم Tests](CONTRIBUTING.md#tests) منه. ومسرد كل المصطلحات هو
[CONTEXT.md](CONTEXT.md).

## لماذا «RelayQA»؟

الفحص سباق تتابع. يجد الفاحص خطأً فيسلّم التذكرة؛ ويصلحه مطوّر أو وكيل ويعيدها مع الـcommit؛ ثم يعيد الفاحص فحصه.
يتنقل العمل من يد إلى يد حتى يثبت، ويحفظ RelayQA كل تسليم في الخط الزمني للتذكرة.

## ما يأتي لاحقاً

التالي، بهذا الترتيب:

1. المحور (hub): يعمل الوكيل على التذاكر بلا محرّر مفتوح، والأداة تسلّمه العمل عبر اتصال حيّ.
2. يرتبط الوكيل بـOAuth، بلا رمز تنسخه.
3. يبدأ المشروع الجديد من قالب.
4. تُنشأ فحوص كثيرة من ملف CSV واحد، وتُعرض كل الصفوف قبل أن يُكتب شيء.

الأفكار والأسئلة: [النقاشات](https://github.com/Relay-JO/relayqa/discussions).

## الرخصة

رخصة RelayQA هي [AGPL-3.0](LICENSE)، مع شرط مضاف واحد: كل نسخة تُبقي عبارة `Built with RelayQA` في واجهتها، كما يقول
[NOTICE](NOTICE). والمجلد `plugin/` مرخّص برخصة MIT ([plugin/LICENSE](plugin/LICENSE)).

</div>
