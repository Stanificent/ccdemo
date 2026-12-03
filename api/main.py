import os
from typing import Annotated, Literal

import psycopg
from fastapi import FastAPI, HTTPException, Query
from psycopg.rows import class_row
from pydantic import BaseModel, Field

Cuisine = Literal["Italian", "French", "Japanese", "Mexican", "Other"]


class RecipeBase(BaseModel):
    name: str = Field(min_length=1)
    cuisine: Cuisine
    preparation_time: int = Field(gt=0)
    is_vegetarian: bool = False


class Recipe(RecipeBase):
    id: int


class RecipeCreate(RecipeBase):
    pass


def connect():
    # One connection per request; rows come back as Recipe objects.
    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=class_row(Recipe))


app = FastAPI(
    title="Recipe API",
    description="Restaurant Recipe API with PostgreSQL",
)


@app.get("/recipes", response_model=list[Recipe])
def get_recipes(
    cuisine: Annotated[Cuisine | None, Query(description="Filter by cuisine")] = None,
    is_vegetarian: bool | None = None,
):
    sql = "SELECT * FROM recipe WHERE TRUE"
    params = []

    if cuisine is not None:
        sql += " AND cuisine = %s"
        params.append(cuisine)

    if is_vegetarian is not None:
        sql += " AND is_vegetarian = %s"
        params.append(is_vegetarian)

    with connect() as conn:
        return conn.execute(sql, params).fetchall()



@app.get("/recipes/{recipe_id}", response_model=Recipe)
def get_recipe(recipe_id: int):
    with connect() as conn:
        recipe = conn.execute(
            "SELECT * FROM recipe WHERE id = %s", (recipe_id,)
        ).fetchone()

    if recipe is None:
        raise HTTPException(status_code=404, detail="Recipe not found")

    return recipe






@app.post("/recipes", response_model=Recipe, status_code=201)
def create_recipe(recipe: RecipeCreate):
    with connect() as conn:
        existing_recipe = conn.execute(
            "SELECT * FROM recipe WHERE name = %s",
            (recipe.name,)
        ).fetchone()

        if existing_recipe is not None:
            raise HTTPException(
                status_code=409,
                detail="Recipe already exists"
            )

        return conn.execute(
            "INSERT INTO recipe (name, cuisine, preparation_time, is_vegetarian) "
            "VALUES (%(name)s, %(cuisine)s, %(preparation_time)s, %(is_vegetarian)s) "
            "RETURNING *",
            recipe.model_dump(),
        ).fetchone()




@app.put("/recipes/{recipe_id}", response_model=Recipe)
def update_recipe(recipe_id: int, recipe: RecipeCreate):
    with connect() as conn:
        updated_recipe = conn.execute(
            "UPDATE recipe SET name = %(name)s, cuisine = %(cuisine)s, "
            "preparation_time = %(preparation_time)s, is_vegetarian = %(is_vegetarian)s "
            "WHERE id = %(id)s RETURNING *",
            recipe.model_dump() | {"id": recipe_id},
        ).fetchone()

    if updated_recipe is None:
        raise HTTPException(status_code=404, detail="Recipe not found")

    return updated_recipe



@app.delete("/recipes/{recipe_id}", response_model=Recipe)
def delete_recipe(recipe_id: int):
    with connect() as conn:
        deleted_recipe = conn.execute(
            "DELETE FROM recipe WHERE id = %s RETURNING *",
            (recipe_id,),
        ).fetchone()

    if deleted_recipe is None:
        raise HTTPException(status_code=404, detail="Recipe not found")

    return deleted_recipe