from agent import TICK,LINE
def route(result,trace):
    """Post-hoc variant. Replace a misattributed line alarm on verified ordered year series."""
    labels=list(result['v2'])
    geom=result['geometry']
    d=trace['views'][-1]['data']
    if (geom.get('uneven_values_at_regular_spacing') and len(geom['years'])>=5
        and d['line']=='ordered_x' and d['order']=='monotone'
        and d.get('positions')==geom['years']):
        if LINE in labels and LINE not in result['v1']:
            labels.remove(LINE)
        if TICK not in labels and len(labels)<3:labels.append(TICK)
    return labels
