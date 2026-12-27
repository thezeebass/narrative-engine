from .template_adapter import generate_beat as template_generate_beat
from .llm_adapter import generate_beat as llm_generate_beat

def get_adapter(name):
    return {"template": template_generate_beat, "llm": llm_generate_beat}[name]
