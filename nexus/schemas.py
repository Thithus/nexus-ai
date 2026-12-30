from datetime import datetime, timezone
from typing import Literal
from pydantic import BaseModel, Field, ConfigDict, field_validator

class Strict(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
class Profile(Strict):
    name:str=Field(min_length=1,max_length=100)
    interests:str=Field(max_length=2000)
    goals:str=Field(max_length=2000)
class Conversation(Strict):
    title:str=Field(default="New conversation",min_length=1,max_length=100)
class Preview(Strict):
    message:str=Field(min_length=1,max_length=4000)
class Chat(Strict):
    reviewed:list[str]=Field(default_factory=list,max_length=3)
    style:Literal["normal","tutor","plan","troubleshoot"]="normal"
    due_check:str=Field(default="",max_length=60)
    message:str=Field(min_length=1,max_length=4000)
    provider:Literal["offline","local","groq","openai","anthropic"]="local"
    confirm_action:bool=False
    approval:str=Field(default="",max_length=100)
    cloud_consent:bool=False
    include_profile:bool=False
    cloud_history:bool=False
    cloud_context:bool=False
class Task(Strict):
    title:str=Field(min_length=1,max_length=300)
    due:datetime|None=None
    @field_validator("due")
    @classmethod
    def tz_required(cls,v):
        if v is not None and v.utcoffset() is None:
            raise ValueError("Due date must include a timezone.")
        return v.astimezone(timezone.utc) if v else None
class TaskUpdate(Strict):
    done:bool
class Memory(Strict):
    label:str=Field(min_length=1,max_length=100)
    content:str=Field(min_length=1,max_length=4000)
class Action(Strict):
    name:Literal["notepad","calculator","paint","task manager","file explorer"]
    confirm:bool=False

class Document(Strict):
    title:str=Field(min_length=1,max_length=180)
    content:str=Field(min_length=1,max_length=40000)
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=False)

class Preferences(Strict):
    folders:list[Literal["Documents","Downloads","Desktop"]]=Field(default_factory=list,max_length=3)
    launch:bool=False
    reminders:bool=True
    show_lab:bool=False
    shortcuts:bool=False
