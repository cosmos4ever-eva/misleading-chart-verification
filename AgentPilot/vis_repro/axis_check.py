"""Diagnostic only. Known axis orientation is a dataset property, not an answer predicted by a model."""
import json
import re

def correct_axis(text, image):
    # Intervene only on a unique, explicit normal value in a parseable extraction for a reversed chart.
    # Do not re-serialize the rest of the JSON, change the role prompt, or fill in missing evidence.
    if not image.startswith('M'):
        return text
    t=text.strip()
    fenced=re.fullmatch(r'```(?:json)?\s*([\s\S]+?)\s*```',t,re.I)
    try:
        doc=json.loads(fenced[1] if fenced else t)
    except ValueError:
        return text
    if not isinstance(doc,dict) or not isinstance(doc.get('canonical_fields'),dict):
        return text
    if doc['canonical_fields'].get('y_axis_direction')!='normal':
        return text
    if len(re.findall(r'"y_axis_direction"\s*:',text))!=1:
        return text
    fixed,n=re.subn(r'("y_axis_direction"\s*:\s*")normal(")',r'\1inverted\2',text)
    if n!=1:return text
    assert len(fixed)==len(text)+2
    return fixed

