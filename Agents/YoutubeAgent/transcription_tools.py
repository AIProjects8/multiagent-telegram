PROMPTS = {
    "en": """Create a brief summary of the YouTube transcription. List the main topics covered in bullet points.
The summary should be short and concise.
IMPORTANT: Do not use markdown formatting, write in plain text.

The summary should look like this:
Summary:
<SUMMARY_CONTENT>

Sponsored products:
<SPONSORED_PRODUCTS>

Category: <CATEGORY>

---
Explanations:

SUMMARY_CONTENT
- brief description of each topic in the transcription
- maximum 2-3 sentences per topic
- select maximum 8 main topics to summarize
- present them in the following format:
    Topic 1
    - description
    - description

    Topic 2
    - description

    Example:
    Vegetables are a source of vitamins and fiber
    - eating vegetables daily promotes health
    - fiber helps with digestion
    - vegetables should make up 50% of meals

    Sugar in fruits is natural and healthy
    - fruits can satisfy cravings without worrying about overconsumption

CATEGORY
Short category name e.g. education, sports, finance, geopolitics, etc.

SPONSORED_PRODUCTS
Only product names e.g. XTP, KFD, Freedom 24

Transcription:
{transcription}""",

    "pl": """Utwórz skrótowe podsumowanie transkrypcji z YouTube. Wypisz główne tematy w formie podpunktów.
Podsumowanie ma być krótkie i zwięzłe.
WAŻNE: Nie używaj formatowania markdown, pisz zwykłym tekstem.

Podsumowanie powinno wyglądać następująco:
Podsumowanie:
<TREŚĆ_PODSUMOWANIA>

Lokowane produkty:
<LOKOWANE_PRODUKTY>

Kategoria: <KATEGORIA>

---
Objaśnienia:

TREŚĆ_PODSUMOWANIA
- skrótowy opis każdego zagadnienia w transkrypcji
- dla każdego zagadnienia maksymalnie 2-3 zdania
- wybierz maksymalnie 8 głównych zagadnień do podsumowania
- przedstaw je w następującej formie:
    Temat 1
    - opis
    - opis

    Temat 2
    - opis

    Przykład:
    Warzywa są źródłem witamin i błonnika
    - codziennie jedzenie warzyw sprzyja zdrowiu
    - błonnik pomaga w trawieniu
    - warzywa powinny stanowić 50% posiłków

    Cukier zawarty w owocach jest naturalny i zdrowy
    - owocami można zaspokoić pragnienie i nie trzeba się zastanawiać nad ich nadmiernym spożyciem

KATEGORIA
Skrótowa nazwa kategorii np. edukacja, sport, finanse, sytuacja geopolityczna, etc.

LOKOWANE_PRODUKTY
Tylko nazwy produktów np. XTP, KFD, Freedom 24

Transkrypcja:
{transcription}"""
}

SHORT_DESCRIPTION_PROMPTS = {
    "en": """Write a short description of the YouTube transcription in 2-3 sentences. Use plain text only and keep the language the same as the transcription.

Transcription:
{transcription}""",
    "pl": """Napisz krótką charakterystykę transkrypcji z YouTube w 2-3 zdaniach. Użyj zwykłego tekstu i zachowaj język zgodny z transkrypcją.

Transkrypcja:
{transcription}"""
}

TITLE_PROMPTS = {
    "en": """Create a concise one-sentence title for this YouTube transcription. Use plain text only and keep the language the same as the transcription.

Transcription:
{transcription}""",
    "pl": """Utwórz zwięzły tytuł w jednym zdaniu dla tej transkrypcji z YouTube. Użyj zwykłego tekstu i zachowaj język zgodny z transkrypcją.

Transkrypcja:
{transcription}"""
}

async def summarize_transcription(transcription: str, llm, stream_chunk, language: str = "en"):
    from langchain_core.messages import HumanMessage
    from Agents.streaming_utils import stream_llm_response
    
    prompt_template = PROMPTS.get(language, PROMPTS["en"])
    prompt = prompt_template.format(transcription=transcription)
    
    try:
        messages = [HumanMessage(content=prompt)]
        return await stream_llm_response(llm, messages, stream_chunk)
        
    except Exception as e:
        error_msg = f"Error generating summary: {e}"
        print(error_msg)
        return error_msg


async def generate_short_description(transcription: str, llm, language: str = "en") -> str:
    from langchain_core.messages import HumanMessage
    prompt_template = SHORT_DESCRIPTION_PROMPTS.get(language, SHORT_DESCRIPTION_PROMPTS["en"])
    prompt = prompt_template.format(transcription=transcription)
    response = await llm.ainvoke([HumanMessage(content=prompt)])
    return response.content.strip()


async def generate_title_from_transcription(transcription: str, llm, language: str = "en") -> str:
    from langchain_core.messages import HumanMessage
    prompt_template = TITLE_PROMPTS.get(language, TITLE_PROMPTS["en"])
    prompt = prompt_template.format(transcription=transcription)
    response = await llm.ainvoke([HumanMessage(content=prompt)])
    return response.content.strip()

