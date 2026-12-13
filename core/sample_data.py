import random
import sys
from datetime import timedelta

from django.apps import apps
from django.conf import settings
from django.contrib.auth.models import Group, Permission
from django.db import OperationalError, ProgrammingError, transaction
from django.db.models import Q
from django.utils import timezone

from advisories.models import Advisory
from education.models import FAQ, Article, Category, Choice, Question, Quiz
from reports.models import SAMPLE_TRACKING_CODES, Assignment, ReportUpdate, WaterSourceReport

from .utils import load_locations

PERMISSION_MODELS = {
    "education": ["category", "article", "faq", "quiz", "question", "choice"],
    "advisories": ["advisory"],
    "reports": ["watersourcereport", "reportphoto", "reportupdate", "assignment"],
}

CATEGORIES = [
    ("Water Treatment", "Boiling, chlorination, solar disinfection and filtration.", "💧", 1),
    ("Safe Storage", "Keeping treated water clean until it is used.", "🪣", 2),
    ("Waterborne Disease Prevention", "Cholera, typhoid, dysentery and diarrhoea.", "🦠", 3),
    ("Hygiene and Sanitation", "Handwashing and keeping water sources clean.", "🧼", 4),
]

ARTICLES = [
    {
        "title": "How to boil water safely",
        "title_sw": "Jinsi ya kuchemsha maji kwa usalama",
        "category": "Water Treatment",
        "summary": "Boiling is the simplest way to make water safe when you cannot be sure it is clean.",
        "summary_sw": "Chemsha maji hadi yachemke kwa nguvu kwa angalau dakika moja ili kuua vijidudu.",
        "body": """
Boiling kills the germs that cause cholera, typhoid, dysentery and other waterborne illnesses. It is a good choice when you have fuel and a clean pot with a lid.

## Steps

1. If the water is cloudy, let it settle or pour it through a clean cloth first.
2. Heat the water until it reaches a rolling boil, with large bubbles breaking the surface.
3. Keep it at a rolling boil for at least 1 minute. At high altitude, above about 2,000 metres, boil for 3 minutes.
4. Let the water cool naturally with the lid on. Do not add ice or water from an untreated source.
5. Pour the cooled water into a clean, covered container for storage.

## Good to know

- Boiling does not remove chemicals or make very dirty water look clear.
- Boil only as much as you need so you do not waste fuel.
- Use boiled water for drinking, making baby food, brushing teeth and washing fruit that you eat raw.
""",
    },
    {
        "title": "Treating water with chlorine",
        "title_sw": "Kutibu maji kwa klorini",
        "category": "Water Treatment",
        "summary": "Chlorine tablets and liquid are cheap, quick and effective when used as directed.",
        "summary_sw": "Vidonge na kimiminika cha klorini ni njia nafuu na ya haraka ya kutibu maji.",
        "body": """
Chlorine products made for drinking water are sold in pharmacies and many shops. They kill most germs in clear water within about 30 minutes.

## How to use it

1. Choose a product made for treating drinking water and check the expiry date.
2. If the water is cloudy, filter it through a clean cloth first. Dirt uses up the chlorine.
3. Measure the dose for your container size exactly as the product label says.
4. Mix well and cover the container.
5. Wait at least 30 minutes before drinking.

## Good to know

- The water should have a faint chlorine smell afterwards. If there is none, the dose may have been too low or the water too dirty, so ask a health worker for advice.
- Store chlorine in a cool, dark place, tightly closed and out of reach of children.
- Never mix chlorine products with other chemicals.
- Chlorine does not remove chemical pollutants.
""",
    },
    {
        "title": "Solar disinfection (SODIS) with plastic bottles",
        "title_sw": "",
        "category": "Water Treatment",
        "summary": "Sunlight and clear plastic bottles can make clear water safer when you have no fuel or chlorine.",
        "summary_sw": "",
        "body": """
Solar disinfection, or SODIS, uses sunlight to reduce germs in clear water. It works best on hot, sunny days.

## Steps

1. Use clean, clear PET plastic bottles of 2 litres or less. Avoid scratched or coloured bottles.
2. Remove labels so sunlight can pass through.
3. Fill the bottle with clear water. If the water is cloudy, filter it first.
4. Close the cap and shake the bottle for about 20 seconds.
5. Lay the bottle on a roof or a reflective surface in direct sun for at least 6 hours. If the sky is mostly cloudy, leave it for 2 days in a row.
6. Drink straight from the bottle or pour into a clean cup.

## Good to know

- SODIS does not work on very cloudy water or in heavy rain.
- It does not remove chemicals.
- Keep a few bottles in rotation so you always have treated water ready.
""",
    },
    {
        "title": "Filtering water before you treat it",
        "title_sw": "",
        "category": "Water Treatment",
        "summary": "Filtering removes dirt so boiling, chlorine and sunlight work better.",
        "summary_sw": "",
        "body": """
Dirt and particles can shield germs from treatment. Filtering cloudy water first makes every other method work better.

## Simple options

- A clean cotton cloth folded several times and used to strain water into a clean container.
- Letting water stand in a covered container for several hours, then pouring off the clear top part.
- A ceramic or sand filter, or a biosand filter, if you have access to one.

## Good to know

- Most simple filters improve clarity but may not remove all germs, so boil, chlorinate or use sunlight afterwards unless the filter maker says otherwise.
- Wash cloths and filters with soap and safe water regularly and dry them in the sun.
- Replace filter parts as the maker advises.
""",
    },
    {
        "title": "Storing drinking water safely",
        "title_sw": "Kuhifadhi maji ya kunywa kwa usalama",
        "category": "Safe Storage",
        "summary": "Clean water can become unsafe again if it is stored or handled carelessly.",
        "summary_sw": "Maji safi yanaweza kuchafuka tena yakihifadhiwa vibaya. Tumia chombo safi chenye mfuniko na bomba.",
        "body": """
Many people get sick from water that was safe when treated but became contaminated at home. Safe storage protects your effort.

## What to do

- Use a clean container with a narrow mouth or a tap near the bottom, and always keep it covered.
- Wash the container with soap and rinse it with treated water before filling it.
- Keep the container off the floor and away from animals and children.
- Pour water out or use the tap. Never dip cups or hands into the container.
- Use a clean cup that is only for drinking water.
- Empty and clean the container every few days.

## Good to know

- Wash your hands before collecting or serving water.
- Treat water again if it has been stored uncovered or you are unsure about it.
""",
    },
    {
        "title": "Handwashing with soap: when and how",
        "title_sw": "Kunawa mikono kwa sabuni",
        "category": "Hygiene and Sanitation",
        "summary": "Handwashing with soap is one of the most effective ways to prevent diarrhoea.",
        "summary_sw": "Kunawa mikono kwa sabuni na maji safi ni njia bora ya kuzuia kuhara.",
        "body": """
Germs from stool can reach water and food on unwashed hands. Washing with soap breaks that chain.

## When to wash

- After using the toilet or cleaning a child who has used the toilet
- Before preparing or eating food
- Before feeding a child
- After handling animals or waste
- After caring for someone who is sick

## How to wash

1. Wet your hands with clean water and apply soap.
2. Rub palms, backs of hands, between fingers and under nails for at least 20 seconds.
3. Rinse well with clean water.
4. Dry in the air or with a clean cloth.

## Good to know

- A simple tippy tap made from a jerrycan and a string is a low-cost handwashing station.
- If soap is not available, ash and water is a short-term alternative.
- Keep soap near the toilet and the kitchen.
""",
    },
    {
        "title": "Preventing cholera and typhoid",
        "title_sw": "",
        "category": "Waterborne Disease Prevention",
        "summary": "Both diseases spread through contaminated water and food, and both can be prevented.",
        "summary_sw": "",
        "body": """
Cholera and typhoid spread when water or food is contaminated with stool. Safe water, handwashing and safe food keep families protected.

## Cholera

Cholera causes sudden, heavy watery diarrhoea, often with vomiting and cramps. It can cause serious dehydration within hours. Start oral rehydration solution (ORS) and go to a health facility urgently.

## Typhoid

Typhoid usually causes a fever that rises over several days, with headache, weakness and stomach pain. It needs a proper diagnosis and treatment at a health facility. Vaccines exist, so ask your clinic about them.

## Prevention

- Drink only boiled, chlorinated or otherwise treated water.
- Wash hands with soap after the toilet and before handling food.
- Cook food thoroughly, eat it hot and cover leftovers.
- Wash fruit and vegetables with safe water.
- Use a latrine and keep waste away from water sources.
""",
    },
    {
        "title": "Diarrhoea and dysentery: prevention and first steps",
        "title_sw": "",
        "category": "Waterborne Disease Prevention",
        "summary": "Know the warning signs, keep drinking fluids and know when to go to a health facility.",
        "summary_sw": "",
        "body": """
Diarrhoea means three or more loose stools in a day. Dysentery is diarrhoea with blood in the stool. Both can be dangerous, especially for babies, young children and older people.

## Prevention

- Use treated water and store it safely.
- Wash hands with soap at the key times.
- Use latrines and dispose of children's stool safely.
- Breastfeed babies and keep feeding bottles and utensils clean.

## First steps at home

1. Give plenty of fluids. Mix oral rehydration solution (ORS) exactly as the packet says, using safe water.
2. Keep feeding, and keep breastfeeding babies.
3. Ask a health worker about zinc for children.

## Go to a health facility if

- There is blood in the stool
- There is a high fever or repeated vomiting
- The person cannot drink, is very sleepy or has sunken eyes
- There is little or no urine
- The patient is a baby, a young child or an older person
- Diarrhoea lasts more than a few days

Do not give anti-diarrhoea medicine or antibiotics unless a health worker prescribes them.
""",
    },
]

FAQS = [
    ("Is boiled water always safe to drink?", "Boiled water is safe from germs if it is stored in a clean, covered container. It is not protected from chemical pollution."),
    ("Can I use bleach from the kitchen to treat water?", "Use only products made for treating drinking water and follow the label. Ask a health worker or pharmacist before using any other product."),
    ("Does cloudy water need special treatment?", "Yes. Filter it through a clean cloth or let it settle first, then boil or chlorinate it."),
    ("How often should I clean my water container?", "Wash it with soap and rinse with treated water every few days, and whenever it looks dirty."),
    ("What should I do if my child has diarrhoea?", "Give ORS and fluids, keep feeding, and take the child to a health facility if there is blood, fever, vomiting, signs of dehydration or if the child is very young."),
    ("How do I report an unsafe water source?", "Use the Report a water source page. You can report anonymously and track your report with the tracking code you receive."),
]

QUIZ = [
    ("How long should water stay at a rolling boil to be made safe?", "Bring water to a rolling boil and keep it there for at least 1 minute. Above about 2,000 metres, boil for 3 minutes.", ["Until it feels warm", "At least 1 minute", "About 10 seconds", "Boiling does not help"], 1),
    ("Why should cloudy water be filtered before adding chlorine?", "Dirt shields germs and uses up the chlorine, so treatment works poorly.", ["It makes the water taste sweet", "Dirt shields germs and uses up chlorine", "Chlorine only works on cloudy water", "It is not necessary"], 1),
    ("How long should you wait after adding chlorine before drinking?", "Wait at least 30 minutes so the chlorine has time to work.", ["1 minute", "5 minutes", "30 minutes", "2 days"], 2),
    ("How long should a clear bottle of water sit in bright sun for SODIS?", "About 6 hours in full sun, or 2 days if it is mostly cloudy.", ["10 minutes", "1 hour", "About 6 hours", "1 week"], 2),
    ("Which container is best for storing drinking water?", "A clean container with a narrow mouth or tap and a cover keeps hands and dirt out.", ["An open bucket", "A clean covered container with a tap", "A basin left on the floor", "Any container with a leak"], 1),
    ("When should you wash your hands with soap?", "Wash after the toilet and before preparing or eating food, among other key times.", ["Only when hands look dirty", "After the toilet and before preparing food", "Only before bed", "Never, water is enough"], 1),
    ("Which is a typical sign of cholera?", "Cholera causes sudden, heavy watery diarrhoea that can quickly dehydrate a person.", ["A skin rash", "Sudden heavy watery diarrhoea", "A cough lasting weeks", "Joint pain"], 1),
    ("What should you give someone with watery diarrhoea while arranging care?", "Oral rehydration solution and other fluids replace what the body loses.", ["Nothing to drink", "Oral rehydration solution and fluids", "Only tea with no sugar", "Strong medicine from a shop"], 1),
    ("What should you do if diarrhoea has blood in it?", "Blood in the stool can mean dysentery. Go to a health facility.", ["Wait a week", "Go to a health facility", "Stop drinking fluids", "Use anything available"], 1),
    ("Which of these water sources should be treated before drinking?", "Water from rivers, ponds and open wells can carry germs and should be treated.", ["Water from rivers, ponds and open wells", "No source ever needs treatment", "Only rainwater", "Only bottled water"], 0),
    ("What is the safest way to take water from a storage container?", "Pouring or using a tap avoids putting dirty hands or cups into the water.", ["Dip a cup into it", "Pour it or use the tap", "Use your hands", "Let children dip their cups"], 1),
]

ADVISORIES = [
    ("Safe water tips for every household", "Treat water from rivers, ponds, springs and open wells before drinking. Boil it, use chlorine made for drinking water, or use solar disinfection, then store it in a covered container. This is a sample advisory.", "info", "", None),
    ("Sample advisory: heavy rains increase contamination risk", "After heavy rain, water sources can become dirty quickly. Filter cloudy water through a clean cloth and then boil or chlorinate it. Wash hands with soap. Seek care if someone has severe diarrhoea.", "warning", "", 21),
    ("Sample alert: treat all drinking water in affected areas", "This is a sample urgent alert shown for demonstration. Boil or chlorinate all drinking water and take anyone with severe watery diarrhoea or bloody stool to a health facility.", "urgent", "Kisumu", 14),
]

SAMPLE_COUNTIES = [
    "Kericho", "Nairobi", "Kisumu", "Nakuru", "Mombasa",
    "Kiambu", "Uasin Gishu", "Kakamega", "Turkana", "Machakos",
]
LANDMARKS = [
    "near the market", "by the primary school", "at the river crossing", "behind the health centre",
    "along the main road", "near the church", "at the shopping centre", "beside the water kiosk",
]
REPORTER_NAMES = [
    "Grace Chebet", "Peter Otieno", "Amina Hassan", "Joseph Kamau",
    "Faith Wanjiru", "Samuel Kiprono", "Lucy Achieng", "Daniel Mutua",
]
ASSIGNEES = [
    "Sub-county public health officer", "Ward environmental health officer", "County water quality team",
]
PUBLIC_NOTES = {
    "under_review": "Thank you. A public health officer is reviewing your report.",
    "verified": "The reported source was checked and the concern was confirmed. Please treat water from this source before drinking.",
    "action_taken": "Follow-up action has been taken, including advice to nearby households on treating water.",
    "closed": "Follow-up is complete and this report is now closed.",
    "rejected": "We could not confirm this report. If the problem continues, please submit a new report.",
}
INTERNAL_NOTES = {
    "under_review": "Field visit scheduled with the ward team.",
    "verified": "Site visit confirmed visible contamination. Sample sent for testing.",
}
FLOW = ["submitted", "under_review", "verified", "action_taken", "closed"]


def ensure_reviewers_group():
    group, _ = Group.objects.get_or_create(name=settings.REVIEWER_GROUP_NAME)
    query = Q()
    for app_label, models in PERMISSION_MODELS.items():
        query |= Q(content_type__app_label=app_label, content_type__model__in=models)
    group.permissions.set(Permission.objects.filter(query))
    return group


def load_categories_and_articles():
    if not Category.objects.exists():
        for name, description, icon, order in CATEGORIES:
            Category.objects.create(name=name, description=description, icon=icon, order=order)
    if not Article.objects.exists():
        for item in ARTICLES:
            category, _ = Category.objects.get_or_create(name=item["category"])
            Article.objects.create(
                title=item["title"],
                title_sw=item["title_sw"],
                summary=item["summary"],
                summary_sw=item["summary_sw"],
                body=item["body"].strip(),
                category=category,
                is_published=True,
            )


def load_faqs():
    if FAQ.objects.exists():
        return
    for order, (question, answer) in enumerate(FAQS, start=1):
        FAQ.objects.create(question=question, answer=answer, order=order)


def load_quiz():
    if Quiz.objects.exists() or Question.objects.exists():
        return
    quiz = Quiz.objects.create(title="Water safety awareness quiz", description="Test what you know about safe drinking water.")
    for text, explanation, choices, correct in QUIZ:
        question = Question.objects.create(quiz=quiz, text=text, explanation=explanation)
        for index, choice in enumerate(choices):
            Choice.objects.create(question=question, text=choice, is_correct=index == correct)


def load_advisories():
    if Advisory.objects.exists():
        return
    now = timezone.now()
    for title, body, severity, county, days in ADVISORIES:
        Advisory.objects.create(
            title=title,
            body=body,
            severity=severity,
            county=county,
            valid_from=now - timedelta(days=1),
            valid_until=now + timedelta(days=days) if days else None,
            is_published=True,
        )


def load_reports():
    if WaterSourceReport.objects.exists():
        return
    rng = random.Random(2026)
    counties = {county["name"]: county for county in load_locations()["counties"]}
    now = timezone.now()
    sources = [code for code, _ in WaterSourceReport.SOURCE_CHOICES]
    problems = [code for code, _ in WaterSourceReport.PROBLEM_CHOICES]
    problem_labels = dict(WaterSourceReport.PROBLEM_CHOICES)
    source_labels = dict(WaterSourceReport.SOURCE_CHOICES)

    remaining = (
        ["submitted"] * 5 + ["under_review"] * 6 + ["verified"] * 7
        + ["action_taken"] * 3 + ["closed"] * 4 + ["rejected"]
    )
    rng.shuffle(remaining)
    statuses = ["verified", "under_review", "action_taken", "submitted"] + remaining

    for index in range(30):
        county_name = SAMPLE_COUNTIES[index] if index < 10 else rng.choice(SAMPLE_COUNTIES)
        county = counties[county_name]
        sub_county = rng.choice(county["sub_counties"])
        ward = rng.choice(sub_county["wards"])
        status = statuses[index]
        illness = index == 3 or rng.random() < 0.3
        chosen = rng.sample(problems, rng.randint(1, 3))
        source = rng.choice(sources)
        days_ago = 6 if index == 3 else rng.randint(2, 120)
        created = now - timedelta(days=days_ago, hours=rng.randint(0, 12))
        landmark = rng.choice(LANDMARKS)
        anonymous = rng.random() < 0.4
        description = (
            f"People {landmark} have noticed {', '.join(problem_labels[c].lower() for c in chosen)} "
            f"at the {source_labels[source].lower()}. About {rng.randint(8, 60)} households use it for drinking and cooking."
        )
        report = WaterSourceReport(
            tracking_code=SAMPLE_TRACKING_CODES[index] if index < len(SAMPLE_TRACKING_CODES) else "",
            source_type=source,
            county=county_name,
            sub_county=sub_county["name"],
            ward=ward,
            village=landmark.capitalize(),
            latitude=round(county["lat"] + rng.uniform(-0.08, 0.08), 5),
            longitude=round(county["lng"] + rng.uniform(-0.08, 0.08), 5),
            description=description,
            observed_problems=chosen,
            illness_reported=illness,
            affected_count=rng.randint(2, 25) if illness else None,
            date_observed=(created - timedelta(days=rng.randint(0, 3))).date(),
            status=status,
            priority="high" if illness else rng.choice(["low", "medium", "medium"]),
            is_anonymous=anonymous,
            is_sample=True,
            reporter_name="" if anonymous else rng.choice(REPORTER_NAMES),
            reporter_phone="" if anonymous else "07" + "".join(str(rng.randint(0, 9)) for _ in range(8)),
        )
        report.save()
        steps = FLOW[1 : FLOW.index(status) + 1] if status in FLOW else ["under_review", "rejected"]
        previous, stamp, verified_at = "submitted", created, None
        for step in steps:
            stamp = min(stamp + timedelta(days=rng.randint(1, 3)), now - timedelta(hours=1))
            if step in INTERNAL_NOTES:
                internal = ReportUpdate.objects.create(report=report, note=INTERNAL_NOTES[step], is_public=False)
                ReportUpdate.objects.filter(pk=internal.pk).update(created_at=stamp)
            public = ReportUpdate.objects.create(
                report=report, note=PUBLIC_NOTES[step], old_status=previous, new_status=step, is_public=True
            )
            ReportUpdate.objects.filter(pk=public.pk).update(created_at=stamp)
            if step == "verified":
                verified_at = stamp
            previous = step
        if status in ("action_taken", "closed") and not verified_at:
            verified_at = stamp
        WaterSourceReport.objects.filter(pk=report.pk).update(created_at=created, verified_at=verified_at)
        if status in ("under_review", "verified", "action_taken", "closed"):
            assignment = Assignment.objects.create(
                report=report,
                assignee_name=rng.choice(ASSIGNEES),
                due_date=(created + timedelta(days=7)).date(),
                outcome="" if status == "under_review" else "Site visited, advice given and the source flagged for follow-up testing.",
            )
            Assignment.objects.filter(pk=assignment.pk).update(created_at=created + timedelta(days=1))


def load_sample_data():
    with transaction.atomic():
        load_categories_and_articles()
        load_faqs()
        load_quiz()
        load_advisories()
        load_reports()


def post_migrate_handler(sender, **kwargs):
    if kwargs.get("using", "default") != "default":
        return
    if sys.argv[1:2] == ["test"]:
        return
    last = [config for config in apps.get_app_configs() if config.models_module][-1]
    if sender.name != last.name:
        return
    try:
        ensure_reviewers_group()
        if settings.AUTO_LOAD_SAMPLE_DATA:
            load_sample_data()
    except (OperationalError, ProgrammingError):
        return
