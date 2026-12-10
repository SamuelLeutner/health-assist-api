from sqlmodel import Field, SQLModel

class Conversation(SQLModel, table=True):
    id: str = Field(primary_key=True)
    user_id: int = Field(foreign_key="users.id", index=True)
    nome: str = Field(index=True, max_length=100)
