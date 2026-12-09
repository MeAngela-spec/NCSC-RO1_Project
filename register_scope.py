"""Validate import destinations without changing source worksheet fields."""
from register_catalog import definition

DIRECTIONS = ('incoming','outgoing')

def direction_for(key, value):
    value = str(value or '')
    if value not in ('',*DIRECTIONS):
        raise ValueError('Choose Incoming or Outgoing.')
    if value and key != 'internal-1':
        raise ValueError('Incoming/Outgoing applies only to the Internal correspondence register.')
    return value

def bind_destination(result, kind=None, key='', direction=''):
    """Bind at preview time; the server retains this result through confirmation."""
    if kind not in (None,'auto','internal','external'):
        raise ValueError('Choose an Internal or External import destination.')
    target = definition(key) if key else None
    if key and (not target or target['kind']!=kind):
        raise ValueError('The destination worksheet does not belong to this register.')
    direction_key = (key or 'internal-1') if kind == 'internal' else key
    direction_for(direction_key, direction)
    for dataset in result['datasets']:
        actual = definition(dataset.get('register_key'))
        if actual and kind in ('internal','external') and actual['kind']!=kind:
            raise ValueError(dataset['name']+' belongs to '+actual['kind'].title()+'. Open that register to import this workbook. Nothing was imported.')
        if not actual and kind is not None:
            if not target:
                raise ValueError('Choose the destination register and worksheet for '+dataset['name']+'.')
            dataset['register_key']=target['key']
            dataset['preserve_source']=True
            actual=target
        dataset['internal_direction']=direction if actual and actual['key']=='internal-1' else ''
        dataset['destination_kind']=actual['kind'] if actual else 'external'
    return result
