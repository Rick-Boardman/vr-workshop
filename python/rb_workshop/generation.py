from pathlib import Path
from tempfile import TemporaryDirectory
from .sculpt import SurfaceError

def develop(studio,text,*,places,sources,api,briefs,scope,repair=None,revision=None,reference_view=None):
    """Trusted hosts provide the stage contract, never guest-controlled paths."""
    generate,concept,surface=studio.generate,studio.concept,studio.surface
    with TemporaryDirectory(dir=studio.scratch,prefix='workshop-build-') as folder:
        work=Path(folder)
        context=dict(sources={k:v[:1000] for k,v in sources.items()},request=text,interface=api,
                     places=places)
        rework=bool(repair and repair.get('strategy')=='rework')
        if repair:
            context['review']=str(repair.get('diagnostic',''))[:1500]
            context['strategy']=('Reconstruct weak areas from a new detailed ComfyUI reference. Supply conceptPrompt. Change construction and movement strategy, preserving successful traits.' if rework else 'Repair the specific review findings and preserve successful details.')
        if revision:
            context['request']=dict(original=revision['original'],title=revision['title'],feedback=text,
                priority='The latest request supersedes the old count and design. The engine removes the old version automatically. Generate only its replacement.' if revision.get('replace') else 'Latest feedback overrides conflicting original details.')
            context['existingSource']=revision['source']
        plan=generate(briefs['plan'],
                      context,dict(type='object',properties=dict(portraitPrompt=dict(type="string"),rigged=dict(type="boolean"),plan=dict(type='string'),materialPrompt=dict(type='string'),conceptPrompt=dict(type='string')),required=['portraitPrompt','rigged','plan','conceptPrompt','materialPrompt'],additionalProperties=False),picture=(repair or {}).get('picture') or (revision or {}).get('picture'),reference=reference_view)
        prompt=plan['conceptPrompt'].strip()
        if rework:
            prompt=prompt or 'Detailed full subject, natural proportions, realistic materials, studio reference. '+plan['plan']
        if plan['rigged']:
            try:
                rig,model=studio.create_rig(work,prompt or plan['plan'],plan['portraitPrompt'],
                                            dict(request=context['request'],plan=plan['plan']),rework)
                if not rig['usable']:
                    return dict(kind='edition',operations=[],studyFailed=True,
                                title='Reference rejected. '+rig['problem'][:300])
            except SurfaceError as error:
                print('[Workshop] rejected export',error,flush=True)
                return dict(kind='edition',operations=[],studyFailed=True,
                            title=str(error)+'. Rework the shape with aligned views and clear landmarks.')
            except ValueError as error:
                print('[Workshop] rejected profile',type(error).__name__,flush=True)
                return dict(kind='edition',operations=[],studyFailed=True,
                            title='The outline or skeleton failed validation. Separate visible limbs and use a clean, isolated profile.')
            source=generate(briefs['controller'],
                dict(context=context,plan=plan['plan'],height=rig['height'],prior=(repair or {}).get('source')),code=True)
            if not source.startswith('function frame') or len(source)>15000:
                return dict(kind='edition',operations=[],studyFailed=True,title='The movement program did not fit the stage. Simplify the controller.')
            report=generate(briefs['check_rig'],
                dict(request=context['request'],source=source),dict(type='object',properties=dict(title=dict(type='string'),matches=dict(type='boolean'),evidence=dict(type='string')),required=['title','matches','evidence'],additionalProperties=False),picture=(work/'guide.png').read_bytes())
            return dict(kind='edition',surface=model,title=report['title'][:80],review=report['evidence'][:240],
                        rejected=not report['matches'],operations=[[scope,'extension',source]])
        reference=concept(prompt[:800]) if (not repair or rework) and prompt else None
        inputs=dict(request=context['request'],design=plan['plan'],stage=api)
        if revision:
            inputs['currentSource']=revision['source']
            inputs['task']='Replace this one feature in place. Implement the feedback on the existing code. Keep its location, scale, count, interactions and motion unless explicitly changed. Return the entire revised function. The first image if present is the existing or failed design.'
        if reference: inputs['reference']='Use the attached concept art for proportions and identity. Respect the requested count.'

        if repair:
            inputs['failedSource']=str(repair.get('source',''))[:15000]
            inputs['repairInstructions']=context['strategy']+' Return complete corrected JS.'
            inputs['lastError']=context['review']
        source=generate(briefs['draw'],inputs,code=True,picture=(repair or revision or {}).get('picture'),reference=reference,views=[reference_view])
        if not source.strip():
            return dict(kind='edition',title='No source was generated. Nothing was installed.',operations=[])
        if source.startswith('UNSUPPORTED'):
            return dict(kind='edition',operations=[],title=source[:160])
        # Some responses contain only the function body. It still runs solely in the guest.
        if not source.startswith('function frame') and source.startswith(('const ', 'let ', 'return ')):
            source='function frame(t,p){\n'+source+'\n}'
        if len(source)>15000: raise ValueError('extension size')
        (work/'candidate.js').write_text(source,encoding='utf8')
        report=generate(briefs['check_source'],
            dict(request=context['request'],source=source,previous=revision['source'] if revision else None),dict(type='object',properties=dict(title=dict(type='string'),matches=dict(type='boolean'),evidence=dict(type='string')),required=['title','matches','evidence'],additionalProperties=False))
        return dict(kind='edition',surface=surface(plan['materialPrompt']),title=report['title'][:80],review=report['evidence'][:240],
                    rejected=not report['matches'],operations=[[scope,'extension',source]])
