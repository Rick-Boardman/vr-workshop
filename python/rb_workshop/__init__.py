"""Host-configured local asset generation. No provider or world state is global."""
from functools import partial
from pathlib import Path
from . import art, sculpt, review
from .sculpt import SurfaceError, validate_export

class Workshop:
    def __init__(self, *, generate, scratch, models, blender, container, bounds, standard, trial_rules):
        if len(bounds)!=3 or any(lo>=hi for lo,hi in bounds):
            raise ValueError('Expected three ordered stage bounds')
        self.models=Path(models)
        self.scratch=Path(scratch)
        self.scratch.mkdir(parents=True,exist_ok=True)
        self.generate=generate
        self.blender=str(blender)
        self.concept=partial(art.concept,container=container)
        self.surface=partial(art.surface,concept=self.concept,scratch=self.scratch,blender=self.blender)
        self.render=partial(art.render,scratch=self.scratch,blender=self.blender,bounds=bounds)
        self.inspect_image=partial(review.inspect_image,generate=generate,render=self.render,
                                   standard=standard,trial_rules=trial_rules)

    def create_rig(self, work, prompt, portrait, brief, rework=False):
        """Use a fresh private job folder for each attempt."""
        sculpt.profile(work,prompt,portrait,concept=self.concept)
        rig=sculpt.design(work,brief,generate=self.generate)
        if not rig['usable']:
            return rig,None
        return rig,sculpt.build(work,rig,rework,models=self.models,blender=self.blender)
