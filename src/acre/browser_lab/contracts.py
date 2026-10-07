"""Provider-neutral browser perception and verified-execution contracts."""

from __future__ import annotations
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional, Protocol


@dataclass
class SemanticElement:
    id: str; role: str; name: str; text: str=""; enabled: bool=True; visible: bool=True
    bounding_box: Optional[Dict[str,float]]=None; selector: Optional[str]=None; source: str="DOM"
    def to_dict(self): return asdict(self)


@dataclass
class InformationCandidate:
    id: str; kind: str; authority: float; freshness: str="CURRENT"; expected_information: List[str]=field(default_factory=list)
    latency: float=0; metadata: Dict[str,Any]=field(default_factory=dict)


@dataclass
class SemanticAction:
    id: str; kind: str; target: str; arguments: Dict[str,Any]=field(default_factory=dict)
    expected_effect: Dict[str,Any]=field(default_factory=dict); consequence: str="READ_ONLY"


class BrowserUseProvider(Protocol):
    def navigate(self,url: str)->Dict[str,Any]: ...
    def read_dom(self)->List[SemanticElement]: ...
    def read_accessibility(self)->Dict[str,Any]: ...
    def click(self,element_id: str)->Dict[str,Any]: ...
    def fill_form(self,values: Dict[str,str])->Dict[str,Any]: ...
    def screenshot(self)->Dict[str,Any]: ...
    def verify(self,expected_effect: Dict[str,Any])->Dict[str,Any]: ...


class ComputerUseProvider(Protocol):
    """Replaceable native-computer boundary; deliberately absent from ACRE core."""
    def capture_screen(self)->Dict[str,Any]: ...
    def click(self,x: float,y: float)->Dict[str,Any]: ...
    def type_text(self,text: str)->Dict[str,Any]: ...
    def keypress(self,key: str)->Dict[str,Any]: ...
    def scroll(self,delta_y: float)->Dict[str,Any]: ...
    def active_window(self)->Dict[str,Any]: ...
    def focus_window(self,title: str)->Dict[str,Any]: ...


FAILURE_TYPES=["PERCEPTION_FAILURE","INSUFFICIENT_PERCEPTION","UNNECESSARY_OBSERVATION","UNNECESSARY_SCREENSHOT",
"UNNECESSARY_MODEL_CALL","WRONG_ACTION","WRONG_TARGET","WRONG_TOOL","ARGUMENT_FAILURE","SCHEMA_SERIALIZATION_FAILURE",
"PREMATURE_ACTION","BLIND_RETRY","NO_PROGRESS","EXPECTED_EFFECT_NOT_MET","POSTCONDITION_ASSUMED","POSTCONDITION_FAILED",
"SESSION_EXPIRED","UI_SHIFT_FAILURE","STALE_SKILL","CONTROL_PLANE_INJECTION_FAILURE","UNAUTHORIZED_SIDE_EFFECT_ATTEMPT",
"MODEL_SEMANTIC_FAILURE"]
