#!/usr/bin/env python3
"""مولّد المواضيع الآلي — ينتج آلاف الأسطر الفريدة بـالصيغة:
   narration | caption | tags
من قاعدة موديلات + عائلات قوالب. يضمن عدم تكرار العناوين وتطابق وسوم EN/AR.
التشغيل: python3 scripts/build_topics_gen.py [--limit N]
"""
import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EN = ROOT / "topics.en.txt"
AR = ROOT / "topics.txt"

M = {
    "e30m3": dict(en="the E30 M3", ar="إم30", tag="m3,e30",
                  era_en="the homologation original", era_ar="الأصل التومولوجي الأول",
                  trait_en="a race-bred four-cylinder icon", trait_ar="أيقونة رباعية من حلبة السباق"),
    "e36m3": dict(en="the E36 M3", ar="إم36", tag="m3,e36",
                  era_en="the balanced middle child", era_ar="الطفل الأوسط المتوازن",
                  trait_en="an inline-six that rewards smooth drivers", trait_ar="سداسي خطية كافأ القيادة السلسة"),
    "e46m3": dict(en="the E46 M3", ar="إم46", tag="m3,e46",
                  era_en="the last naturally aspirated purist", era_ar="آخر المتشددين بالتنفس الطبيعي",
                  trait_en="an S54 that sings past8,000 rpm", trait_ar="إس54 يغني بعد8000 دورة"),
    "e92m3": dict(en="the E92 M3", ar="إم92", tag="m3,e92",
                  era_en="the V8 farewell", era_ar="وداع ثماني الأسطوانات",
                  trait_en="a high-revving V8 with a mechanical soul", trait_ar="ثماني عالي الدوران بروح ميكانيكية"),
    "g80m3": dict(en="the G80 M3", ar="إم G80", tag="m3,g80",
                  era_en="the twin-turbo present", era_ar="الحاضر بالتيربو المزدوج",
                  trait_en="brutal torque with modern precision", trait_ar="عزم وحشي بدقّة حديثة"),
    "m2": dict(en="the M2", ar="إم2", tag="m2,compact",
               era_en="the playful compact", era_ar="الصغيرة المرحة",
               trait_en="short wheelbase, long grins", trait_ar="قاعدة عجلات قصيرة وابتسامات طويلة"),
    "e39m5": dict(en="the M5 E39", ar="إم5 E39", tag="m5,e39",
                  era_en="the gentleman's hammer", era_ar="المطرقة المهذبة",
                  trait_en="a V8 in a business suit", trait_ar="ثماني ببدلة رسمية"),
    "e60m5": dict(en="the M5 E60", ar="إم5 E60", tag="m5,e60",
                  era_en="the high-revving scream", era_ar="الصرخة عالية الدوران",
                  trait_en="a Formula1-derived V10 heart", trait_ar="قلب V10 من سلالة الفورمولا1"),
    "f90m5": dict(en="the M5 F90", ar="إم5 F90", tag="m5,f90",
                  era_en="the all-weather weapon", era_ar="سلاح كل الطقس",
                  trait_en="super sedan grip with family comfort", trait_ar="قبضة سيدان خارقة وراحة عائلية"),
    "g90m5": dict(en="the M5 G90", ar="إم5 G90", tag="m5,g90",
                  era_en="the hybrid brute", era_ar="الوحش الهجين",
                  trait_en="electrified torque, unlimited confidence", trait_ar="عزم كهربائي وثقة بلا حدود"),
    "m1": dict(en="the M1", ar="إم1", tag="m1,supercar",
               era_en="the first M car ever", era_ar="أول سيارة إم في التاريخ",
               trait_en="a mid-engine supercar with a Munich heartbeat", trait_ar="سوبركار بمحرك في المنتصف ونبض ميونخ"),
    "csl": dict(en="the3.0 CSL", ar="ثلاثة لترات كاس إل", tag="classic,csl",
                era_en="the homologation legend", era_ar="أسطورة التومولوجيا",
                trait_en="the coupe that made racing famous", trait_ar="الكوبيه الذي جعل السباق شهيراً"),
    "e46csl": dict(en="the E46 M3 CSL", ar="إم3 كاس إل", tag="e46,csl,m3",
                   era_en="the lightweight perfectionist", era_ar="المتشددة الخفيفة",
                   trait_en="carbon roof, no back seat, all emotion", trait_ar="سقف كربون بلا مقعد خلفي وكل العاطفة"),
    "tii": dict(en="the2002tii", ar="2002tii", tag="2002,classic",
                era_en="the shark that saved BMW", era_ar="القرش الذي أنقذ بي إم دبليو",
                trait_en="fuel injection and giant-slayer attitude", trait_ar="حقن وقود وموقف صغير يهزم الكبار"),
    "z4m": dict(en="the Z4 M", ar="زي4 إم", tag="z4,classic",
                era_en="the roadster purist", era_ar="الروودستر المتشدد",
                trait_en="a short wheelbase and an S54 soundtrack", trait_ar="قاعدة قصيرة وصوت S54"),
    "i8": dict(en="the i8", ar="آي8", tag="i8,electric",
               era_en="the futurist", era_ar="المستقبلي",
               trait_en="butterfly doors and a three-cylinder dream", trait_ar="أبواب فراشة وحلم بثلاث أسطوانات"),
    "i3": dict(en="the i3", ar="آي3", tag="i3,electric",
               era_en="the science project", era_ar="المشروع العلمي",
               trait_en="a carbon city car that aged into a classic", trait_ar="سيارة كربونية للمدينة كبرت لتصبح كلاسيكية"),
    "i4": dict(en="the i4 M50", ar="آي4 إم50", tag="i4,m50",
               era_en="the electric sprinter", era_ar="الكهربائية الانقضاضية",
               trait_en="instant torque in a four-door silhouette", trait_ar="عزم فوري في هيكل أربعة أبواب"),
    "x5m": dict(en="the X5 M", ar="إكس5 إم", tag="x5m,suv",
                era_en="the sleeper hauler", era_ar="النايمة الحاملة",
                trait_en="family space with supercar acceleration", trait_ar="مساحة عائلية بتسارع سوبركار"),
    "x6m": dict(en="the X6 M", ar="إكس6 إم", tag="x6m,suv",
                era_en="the statement coupe-SUV", era_ar="بيان الكوبيه الحامل",
                trait_en="roofline drama with M blood", trait_ar="دراما بسقف منحدر ودم إم"),
    "x3m": dict(en="the X3 M", ar="إكس3 إم", tag="x3m,suv",
                era_en="the mischievous family car", era_ar="العائلية الشقية",
                trait_en="child seats and track brakes", trait_ar="مقاعد أطفال ومكابح حلبة"),
    "m3touring": dict(en="the M3 Touring", ar="إم3 استيشن", tag="m3,touring",
                      era_en="the wagon that does it all", era_ar="العربة التي تفعل كل شيء",
                      trait_en="race engine with a boot for the dog", trait_ar="محرك سباق وصندوق للكلب"),
    "m760": dict(en="the M760Li", ar="إم760", tag="m760,7series",
                 era_en="the silent V12 flagship", era_ar="راية V12 الصامتة",
                 trait_en="twelve cylinders of effortless luxury", trait_ar="اثنتا عشرة أسطوانة من الفخامة"),
    "m4": dict(en="the M4", ar="إم4", tag="m4,coupe",
               era_en="the coupe that split opinions", era_ar="الكوبيه التي أثارت الآراء",
               trait_en="a grand tourer with racing reflexes", trait_ar="غران تورر بردود فعل سباق"),
    "m8": dict(en="the M8", ar="إم8", tag="m8,grand",
               era_en="the luxury weapon", era_ar="السلاح الفاخر",
               trait_en="five-star comfort that laps tracks", trait_ar="راحة خنج نجوم تدير حلبات"),
    "m340i": dict(en="the M340i", ar="إم340i", tag="m340,compact",
                  era_en="the sensible fast one", era_ar="السريعة العاقلة",
                  trait_en="the daily driver that embarrasses sports cars", trait_ar="اليومية التي تحرج السيارات الرياضية"),
    "i7": dict(en="the i7", ar="آي7", tag="i7,electric",
               era_en="the silent throne", era_ar="العرش الصامت",
               trait_en="electric limousine calm", trait_ar="هدوء ليموزين كهربائي"),
    "ix": dict(en="the iX", ar="آيكس", tag="ix,electric",
               era_en="the electric explorer", era_ar="المستكشفة الكهربائية",
               trait_en="SUV presence with zero emissions", trait_ar="حضور دفع رباعي بصفر انبعاثات"),
    "x7": dict(en="the X7", ar="إكس7", tag="x7,suv",
               era_en="the palace on wheels", era_ar="القصر على عجلات",
               trait_en="three rows of Bavarian luxury", trait_ar="ثلاثة صفوف من الفخامة البافارية"),
    "e31": dict(en="the850Ci", ar="850سي آي", tag="e31,classic",
                era_en="the pop-up classic", era_ar="الكلاسيكية برؤوس العدسة",
                trait_en="a V12 grand tourer from the analog nineties", trait_ar="غران تورر V12 من التسعينيات التناظرية"),
    "z3m": dict(en="the Z3 M Coupe", ar="زي3 إم كوبيه", tag="z3,classic",
                era_en="the clown shoe", era_ar="الحذاء المهرج",
                trait_en="a short coupe that corners like it is on rails", trait_ar="كوبيه قصيرة تدخل المنعطفات كأنها على قضبان"),
    "m6v10": dict(en="the M6", ar="إم6", tag="m6,v10",
                  era_en="the V10 grand tourer", era_ar="غران تورر العشر أسطوانات",
                  trait_en="a silent supercar with a back seat", trait_ar="سوبركار صامتة بمقعد خلفي"),
    "m4gts": dict(en="the M4 GTS", ar="إم4 جي تي إس", tag="m4,gts",
                  era_en="the water-injected track special", era_ar="النسخة الخاصة بحقن الماء",
                  trait_en="track weapon with a roll cage soul", trait_ar="سلاح حلبة بروح قفص تقوية"),
    "s54": dict(en="the S54", ar="إس54", tag="engine,s54",
                era_en="the last great NA six", era_ar="آخر ستة ممتاز بالتنفس الطبيعي",
                trait_en="high-revving naturally aspirated art", trait_ar="فن دوران عالي بلا تيربو"),
    "s65": dict(en="the S65", ar="إس65", tag="engine,s65",
                era_en="the V8 anomaly", era_ar="استثناء ثماني الأسطوانات",
                trait_en="four liters of compact V8 drama", trait_ar="أربعة لترات من دراما V8 مدمج"),
    "s85": dict(en="the S85", ar="إس85", tag="engine,s85",
                era_en="the V10 masterpiece", era_ar="تحفة العشر أسطوانات",
                trait_en="the road-going Formula1 V10", trait_ar="V10 الفورمولا1 للشارع"),
    "n54": dict(en="the N54", ar="إن54", tag="engine,n54",
                era_en="the tuner's legend", era_ar="أسطورة المعدّلين",
                trait_en="a twin-turbo six that loves500 hp", trait_ar="سداسي مزدوج التيربو يحب500 حصان"),
    "b58": dict(en="the B58", ar="بي58", tag="engine,b58",
                era_en="the modern workhorse", era_ar="العامل الحديث",
                trait_en="smooth torque everywhere", trait_ar="عزم ملساء في كل مكان"),
    "s58": dict(en="the S58", ar="إس58", tag="engine,s58",
                era_en="the current M heart", era_ar="قلب إم الحالي",
                trait_en="twin-turbo rage in an M suit", trait_ar="غضب مزدوج التيربو ببدلة إم"),
}

GROUPS = [
    ["e30m3", "e36m3", "e46m3", "e92m3", "g80m3", "m340i"],
    ["e39m5", "e60m5", "f90m5", "g90m5", "m6v10"],
    ["m2", "e46csl", "z4m", "m1", "m4", "m4gts"],
    ["x5m", "x6m", "x3m", "m3touring", "x7"],
    ["i3", "i4", "i8", "m760", "i7", "ix", "m8"],
    ["tii", "csl", "e30m3", "z4m", "e31", "z3m"],
    ["s54", "s65", "s85", "n54", "b58", "s58"],
]

CMP_EN = [
    "{a} and {b}: two answers to the same question. {ta} against {tb}. One will live in your garage — the other in your comments. Choose below!",
    "Garage politics starts here: {a} with {ta}, or {b} with {tb}? No wrong answers, only opinions. Type yours below!",
    "Two icons, one parking spot: {a} versus {b}. {ea} meets {eb}. Which key do you take home tonight? Vote below!",
    "The eternal BMW debate: {a} ({ta}) or {b} ({tb})? Screenshot this, argue with friends, then come back and comment!",
    "One spot in the dream garage remains: {a} or {b}? {ea} against {eb}. The comments section decides today!",
    "Petrolhead law: {a} brings {ta}, {b} brings {tb}. Both are correct. Both are wrong. Defend your pick below!",
    "If you could only keep ONE — {a} or {b}? The other gets sold to fund... doesn't matter. Choose and explain!",
    "Blind test: {a} versus {b}. You know the badges, you know the hearts. Which soul fits YOUR driving style? Comment!",
    "Showroom versus street legend: {a} brings {ea}, {b} brings {eb}. Both turn heads, both drain wallets. Which debt do you prefer? Comment!",
    "Dad's dream or racer's tool: {a} ({ta}) versus {b} ({tb}). Pick the one you would actually park at home. Go!",
    "Cold-blooded comparison: {a} vs {b}. {ea} meets {eb} — one is theater, one is mathematics. Choose your medicine!",
    "Feelings versus numbers: {a} with {ta}, {b} with {tb}. Numbers lie sometimes; feelings don't. Which feeling is yours?",
    "Two ways to burn fuel beautifully: {a} and {b}. {ea} or {eb} — waste responsibly below!",
    "Weekend toy decision: {a} ({ea}) or {b} ({eb})? The road is waiting. Vote before the tank empties!",
]
CMP_AR = [
    "سيارتا بي إم دبليو وسؤال واحد: {a} بـ{ta} مقابل {b} بـ{tb}. واحدة ستعيش في مراكبك والثانية في تعليقاتك. اختر أدناه!",
    "جدل المرآب يبدأ هنا: {a} بـ{ta} أم {b} بـ{tb}؟ لا إجابة خاطئة — فقط آراء. اكتب رأيك أدناه!",
    "أيقونتان وموقف واحد: {a} مقابل {b}. {ea} تلتقي {eb}. أي مفتاح تأخذ الليلة؟ صوّت أدناه!",
    "الجدل الأبدي في بي إم دبليو: {a} ({ta}) أم {b} ({tb})؟ صوّر هذه الصفحة وتجادل مع أصدقائك ثم عد واكتب تعليقك!",
    "موقف واحد ظل في مرآب الأحلام: {a} أم {b}؟ {ea} مقابل {eb}. قسم التعليقات يقرر اليوم!",
    "قانون محبي البنزين: {a} تملك {ta}، و{b} تملك {tb}. الاثنين صحيحان وخطأ معاً. دافع عن اختيارك أدناه!",
    "لو اضطررت لاحتفاظ سيارة واحدة فقط — {a} أم {b}؟ الثانية تُباع لتمويل... لا يهم. اختر واشرح!",
    "اختبار أعمى: {a} مقابل {b}. تعرف الشعارات وتعرف القلوب. أي روح تناسب أسلوب قيادتك؟ علّق!",
    "المعرض مقابل أسطورة الشارع: {a} تملك {ea}، و{b} تملك {eb}. الاثنتان تلفتان الأنظار وتفتحان المحافظ. أي دَين تفضّل؟ علّق!",
    "حلم الأب أم أداة السباق: {a} ({ta}) مقابل {b} ({tb}). اختر ما ستراه فعلاً في مركبك. ابدأ!",
    "مقارنة باردة: {a} مقابل {b}. {ea} تلتقي {eb} — واحدة مسرح وأرقام. اختر دواءك!",
    "مشاعر مقابل أرقام: {a} بـ{ta} و{b} بـ{tb}. الأرقام تكذب أحياناً والمشاعر لا. أي مشاعر هي مشاعرك؟",
    "طريقتان لحرق الوقود بجمال: {a} و{b}. {ea} أو {eb} — اهدر بمسؤولية أدناه!",
    "قرار لعبة نهاية الأسبوع: {a} ({ea}) أم {b} ({eb})؟ الطريق ينتظر. صوّت قبل أن يفرغ الخزان!",
]
CMP_CAP_EN = ["{a} vs {b} — which is YOURS? 👇 #BMW",
              "{a} vs {b} — garage debate 👇 #BMW",
              "{a} vs {b} — pick one tonight 👇 #BMW",
              "{a} vs {b} — the eternal debate 👇 #BMW",
              "{a} vs {b} — comments decide 👇 #BMW",
              "{a} vs {b} — defend your pick 👇 #BMW",
              "{a} vs {b} — keep only ONE 👇 #BMW",
              "{a} vs {b} — blind test 👇 #BMW"]
CMP_CAP_EN += ["{a} vs {b} — showroom vs street 👇 #BMW",
               "{a} vs {b} — dad's dream or racer? 👇 #BMW",
               "{a} vs {b} — theater vs math 👇 #BMW",
               "{a} vs {b} — feelings vs numbers 👇 #BMW",
               "{a} vs {b} — burn fuel beautifully 👇 #BMW",
               "{a} vs {b} — weekend toy? 👇 #BMW"]
CMP_CAP_AR = ["{a} مقابل {b} — أيهما يخصك؟ 👇 #أساطيرBMW",
              "{a} مقابل {b} — جدل المرآب 👇 #أساطيرBMW",
              "{a} مقابل {b} — اختر الليلة 👇 #أساطيرBMW",
              "{a} مقابل {b} — الجدال الأبدي 👇 #أساطيرBMW",
              "{a} مقابل {b} — التعليقات تقرر 👇 #أساطيرBMW",
              "{a} مقابل {b} — دافع عن اختيارك 👇 #أساطيرBMW",
              "{a} مقابل {b} — احتفظ بواحدة 👇 #أساطيرBMW",
              "{a} مقابل {b} — اختبار أعمى 👇 #أساطيرBMW"]
CMP_CAP_AR += ["{a} مقابل {b} — المعرض أم الشارع؟ 👇 #أساطيرBMW",
               "{a} مقابل {b} — حلم الأب أم السباق؟ 👇 #أساطيرBMW",
               "{a} مقابل {b} — مسرح أم أرقام؟ 👇 #أساطيرBMW",
               "{a} مقابل {b} — مشاعر أم أرقام؟ 👇 #أساطيرBMW",
               "{a} مقابل {b} — اهدر الوقود بجمال 👇 #أساطيرBMW",
               "{a} مقابل {b} — لعبة نهاية الأسبوع؟ 👇 #أساطيرBMW"]
SINGLE_EN = [
    "Meet {m}: {tr}. {er}. If this car could talk, it would ask one question — would you daily it, winter and summer? Answer below!",
    "Garage rule: every legend gets one spotlight. Today it is {m} — {tr}. First road you would drive it on? Comments are open!",
    "One-word review for {m}: {tr}. Add your word below — best answer might headline the next episode!",
    "Sound check: {m} — {tr}. Eyes closed, engine on: does it hum, roar, or scream? Vote below!",
    "Winter test: {m} — {tr}. Cold start, heated seats, full tank. Would you trust it on a snowy morning? Tell us!",
    "Spec guess: {m} — {tr}. Before you scroll, guess what hides under the hood. Wrong answers are welcome!",
    "Color talk: {m} — {tr}. If you ordered one today, which color would it wear? Paint the comments!",
    "Highway manners: {m} — {tr}. Autobahn straight or mountain switchbacks? Where does it come alive?",
    "Resale math: {m} — {tr}. Buy new, buy used, or sell a kidney? What is the smart move here?",
    "Soundtrack: {m} — {tr}. One song for one drive — what plays while it plays? Drop your track!",
]
SINGLE_AR = [
    "تعرّف على {m}: {tr}. {er}. لو أن السيارة تتكلم لسألت: هل تقودها يومياً في الشتاء والصيف؟ أجب أدناه!",
    "قاعدة المرآب: كل أسطورة لها ضوء واحد. اليوم {m} — {tr}. أول تقودها عليه؟ التعليقات مفتوحة!",
    "مراجعة بكلمة واحدة لـ{m}: {tr}. أضف كلمتك أدناه — أفضل إجابة قد تفتتح الحلقة القادمة!",
    "فحص صوت: {m} — {tr}. أغمض عينيك وشغّل المحرك: هل يطن أم يزأر أم يصرخ؟ صوّت أدناه!",
    "اختبار شتوي: {m} — {tr}. بداية باردة ومدفأة وخزان ممتلئ. هل تثق به في صباح ثلجي؟ احكِ قصتك!",
    "خمّن المواصفات: {m} — {tr}. قبل ما تمرّ، خمّن ما يختفي تحت الغطاء. الإجابات الخاطئة مرحب بها!",
    "حديث الألوان: {m} — {tr}. لو طلبت واحدة اليوم، بأي لون ترتديها؟ اطليق التعليقات!",
    "سلوك الطريق السريع: {m} — {tr}. أوتوبان مستقيم أم منعطفات الجبل؟ أين تنبض حياة؟",
    "حساب إعادة البيع: {m} — {tr}. جديدة مستعملة أم تبيع كلية؟ ما الحركة الذكية هنا؟",
    "الموسيقى: {m} — {tr}. أغنية واحدة لرحلة واحدة — ماذا يعزف بينما تعزف؟ أرسل أغنيتك!",
]
SINGLE_CAP_EN = ["{m}: would you daily it? 👇 #BMW",
                 "{m} spotlight — first road? 👇 #BMW",
                 "{m} in ONE word 👇 #BMW",
                 "{m} sound check: hum or roar? 👇 #BMW",
                 "{m} winter test ❄️ #BMW",
                 "{m} — guess the specs ⚡ #BMW"]
SINGLE_CAP_EN += ["{m}: which color? 🎨 #BMW",
                  "{m}: autobahn or mountains? 🏔️ #BMW",
                  "{m}: the smart buy? 🤔 #BMW",
                  "{m}: your drive soundtrack 🎵 #BMW"]
SINGLE_CAP_AR = ["{m}: هل تقودها يومياً؟ 👇 #أساطيرBMW",
                 "{m} في الضوء — أول طريق؟ 👇 #أساطيرBMW",
                 "{m} بكلمة واحدة 👇 #أساطيرBMW",
                 "{m} فحص صوت: يطن أم يزأر؟ 👇 #أساطيرBMW",
                 "{m} اختبار شتوي ❄️ #أساطيرBMW",
                 "{m} — خمّن المواصفات ⚡ #أساطيرBMW"]
SINGLE_CAP_AR += ["{m}: أي لون؟ 🎨 #أساطيرBMW",
                  "{m}: أوتوبان أم جبل؟ 🏔️ #أساطيرBMW",
                  "{m}: الشراء الذكي؟ 🤔 #أساطيرBMW",
                  "{m}: موسيقى رحلتك 🎵 #أساطيرBMW"]
TRIPLET_EN = [
    "Three generations, one bloodline: {a}, {b}, or {c}? The old school, the middle era, the modern weapon. Which era speaks to you? Vote below!",
    "If the garage fits only two of the three — {a}, {b}, {c} — which one stays home? Defend your math in the comments!",
]
TRIPLET_AR = [
    "ثلاثة أجيال ودم واحد: {a} أو {b} أو {c}؟ المدرسة القديمة والحقبة الوسطى والسلاح الحديث. أي حقبة تتحدث إليك؟ صوّت أدناه!",
    "لو المرآب يتسع لاثنتين فقط من الثلاث — {a}، {b}، {c} — أيهما يبقى؟ دافع عن حسابك في التعليقات!",
]
SEASON_EN = [
    "Winter duties for {m}: {tr}. Snow mode or pure courage? Show us your winter setup in the comments!",
    "Summer roadmap with {m}: {tr}. Windows down, six cylinders or electric hum singing. Where is your first trip? Tell us!",
]
SEASON_AR = [
    "مهام الشتاء مع {m}: {tr}. وضع الثلج أم شجاعة خالصة؟ أرِنا إعدادك الشتوي في التعليقات!",
    "خارطة الصيف مع {m}: {tr}. النوافذ مفتوحة ونغمة الصيف تغنّي. أول رحلة إلى أين؟ أخبرنا!",
]
SEASON_CAP_EN = ["{m} winter setup ❄️ #BMW", "{m} summer roadmap ☀️ #BMW"]
SEASON_CAP_AR = ["{m} إعداد الشتاء ❄️ #أساطيرBMW", "{m} خارطة الصيف ☀️ #أساطيرBMW"]
ENG_EN = [
    "Engine story: the {m}. {tr}. {er}. Munich engineers spent years taming it — drivers spend years enjoying it. Favorite BMW engine? Comment!",
    "Under the hood of the {m}: {tr}. No replacement for displacement say some — electronics say otherwise. Settle it below!",
]
ENG_AR = [
    "قصة محرك: الـ{m}. {tr}. {er}. مهندسو ميونخ أمضوا سنوات لضبطه — والسائقون يستمتعون به لسنوات. أي محرك يعجبك؟ علّق!",
    "تحت غطاء {m}: {tr}. لا بديل لسعة المحرك يقول البعض والآخرون يقولون الإلكترونيات. حسموا الجدال أدناه!",
]
ENG_CAP_EN = ["The story of the {m} 🔧 #BMW #Engine", "The {m}: facts and soul 🔧 #BMW"]
ENG_CAP_AR = ["قصة {m} 🔧 #أساطيرBMW #محرك", "الـ{m}: حقائق وروح 🔧 #أساطيرBMW"]


def caps_of(path):
    out = set()
    for ln in path.read_text(encoding="utf-8").splitlines():
        if ln.strip():
            parts = ln.split("|")
            if len(parts) >= 2:
                out.add(parts[1].strip())
    return out


def clean(s):
    return " ".join(str(s).split()).replace("|", "—")


def merge_tags(*tags):
    seen, out = set(), []
    for t in tags:
        for x in t.split(","):
            if x and x not in seen:
                seen.add(x)
                out.append(x)
    return ",".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=800)
    args = ap.parse_args()
    en_caps, ar_caps = caps_of(EN), caps_of(AR)
    en_lines, ar_lines = [], []

    def add(n_en, c_en, n_ar, c_ar, tag):
        c_en, c_ar = clean(c_en), clean(c_ar)
        if c_en in en_caps or c_ar in ar_caps:
            return False
        en_lines.append(f"{clean(n_en)} | {c_en} | {tag}")
        ar_lines.append(f"{clean(n_ar)} | {c_ar} | {tag}")
        en_caps.add(c_en)
        ar_caps.add(c_ar)
        return True

    made = 0
    keys = list(M.keys())

    #1) مقارنات داخل المجموعات ×8 زوايا
    for g in GROUPS:
        for i in range(len(g)):
            for j in range(i + 1, len(g)):
                a, b = M[g[i]], M[g[j]]
                tag = merge_tags(a["tag"], b["tag"])
                for k in range(len(CMP_EN)):
                    if made >= args.limit:
                        break
                    ne = CMP_EN[k].format(a=a["en"], b=b["en"], ta=a["trait_en"], tb=b["trait_en"],
                                          ea=a["era_en"], eb=b["era_en"])
                    na = CMP_AR[k].format(a=a["ar"], b=b["ar"], ta=a["trait_ar"], tb=b["trait_ar"],
                                         ea=a["era_ar"], eb=b["trait_ar"] and b["era_ar"])
                    ce = CMP_CAP_EN[k].format(a=a["en"], b=b["en"])
                    ca = CMP_CAP_AR[k].format(a=a["ar"], b=b["ar"])
                    if add(ne, ce, na, ca, tag):
                        made += 1
        if made >= args.limit:
            break

    #2) ثلاثيات الأجيال
    for g in GROUPS:
        if made >= args.limit:
            break
        for i in range(len(g)):
            for j in range(i + 1, len(g)):
                for k2 in range(j + 1, len(g)):
                    a, b, c = M[g[i]], M[g[j]], M[g[k2]]
                    tag = merge_tags(a["tag"], b["tag"], c["tag"])
                    for ti in range(len(TRIPLET_EN)):
                        if made >= args.limit:
                            break
                        ne = TRIPLET_EN[ti].format(a=a["en"], b=b["en"], c=c["en"])
                        na = TRIPLET_AR[ti].format(a=a["ar"], b=b["ar"], c=c["ar"])
                        ce = f"{a['en']}, {b['en']} or {c['en']}? 👇 #BMW"
                        ca = f"{a['ar']} أو {b['ar']} أو {c['ar']}؟ 👇 #أساطيرBMW"
                        if add(ne, ce, na, ca, tag):
                            made += 1

    #3) حلقات مفردة ×6 زوايا
    for k3 in keys:
        if made >= args.limit:
            break
        m = M[k3]
        for ai in range(len(SINGLE_EN)):
            if made >= args.limit:
                break
            ne = SINGLE_EN[ai].format(m=m["en"], tr=m["trait_en"], er=m["era_en"])
            na = SINGLE_AR[ai].format(m=m["ar"], tr=m["trait_ar"], er=m["era_ar"])
            ce = SINGLE_CAP_EN[ai].format(m=m["en"])
            ca = SINGLE_CAP_AR[ai].format(m=m["ar"])
            if add(ne, ce, na, ca, m["tag"]):
                made += 1

    #4) مواسم (شتاء/صيف) لكل موديل
    for k4 in keys:
        if made >= args.limit:
            break
        m = M[k4]
        for si in range(2):
            ne = SEASON_EN[si].format(m=m["en"], tr=m["trait_en"])
            na = SEASON_AR[si].format(m=m["ar"], tr=m["trait_ar"])
            ce = SEASON_CAP_EN[si].format(m=m["en"])
            ca = SEASON_CAP_AR[si].format(m=m["ar"])
            if add(ne, ce, na, ca, m["tag"]):
                made += 1

    #5) قصص المحركات
    for k5 in keys:
        m = M[k5]
        if not m["tag"].startswith("engine"):
            continue
        for ei in range(len(ENG_EN)):
            if made >= args.limit:
                break
            ne = ENG_EN[ei].format(m=m["en"], tr=m["trait_en"], er=m["era_en"])
            na = ENG_AR[ei].format(m=m["ar"], tr=m["trait_ar"], er=m["era_ar"])
            ce = ENG_CAP_EN[ei].format(m=m["en"])
            ca = ENG_CAP_AR[ei].format(m=m["ar"])
            if add(ne, ce, na, ca, m["tag"]):
                made += 1

    if not en_lines:
        print("لا جديد — العناوين متاحة كلها مستهلكة")
        return
    with EN.open("a", encoding="utf-8") as f:
        f.write("\n".join(en_lines) + "\n")
    with AR.open("a", encoding="utf-8") as f:
        f.write("\n".join(ar_lines) + "\n")
    tot_en = sum(1 for l in EN.read_text(encoding="utf-8").splitlines() if l.strip())
    tot_ar = sum(1 for l in AR.read_text(encoding="utf-8").splitlines() if l.strip())
    print(f"أُضيف {len(en_lines)} سطراً لكل لغة — الإجمالي EN={tot_en} AR={tot_ar} "
          f"(فريد EN ≈ {tot_en // 4} يوماً عند4/يوم)")


if __name__ == "__main__":
    main()
