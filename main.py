from fastapi import FastAPI, HTTPException,status
from pydantic import BaseModel, Field
from typing import Optional

app = FastAPI()

plans = [
    {"id": 1, "name": "Basic", "duration": 1, "price": 1000, "classes": False, "trainer": False},
    {"id": 2, "name": "Standard", "duration": 3, "price": 2500, "classes": True, "trainer": False},
    {"id": 3, "name": "Premium", "duration": 6, "price": 4500, "classes": True, "trainer": True},
    {"id": 4, "name": "Elite", "duration": 12, "price": 8000, "classes": True, "trainer": True},
    {"id": 5, "name": "Starter", "duration": 2, "price": 1500, "classes": False, "trainer": False}
]

memberships = []
membership_id = 1

class_bookings = []
booking_id = 1
class_counter = 1


class Enroll(BaseModel):
    name: str = Field(min_length=2)
    plan_id: int = Field(gt=0)
    phone: str = Field(min_length=10)
    start: str = Field(min_length=3)
    pay: str = "cash"
    ref: str = ""

class Book(BaseModel):
    member_name: str
    class_name: str
    class_date: str


class NewPlan(BaseModel):
    name: str = Field(min_length=2)
    duration: int = Field(gt=0)
    price: int = Field(gt=0)
    classes: bool = False
    trainer: bool = False


def find_plan(pid):
    for p in plans:
        if p["id"] == pid:
            return p
    return None


def fee_calc(price, dur, pay, ref):
    base = price
    disc1 = 0
    disc2 = 0

    if dur >= 12:
        disc1 = 0.2
    elif dur >= 6:
        disc1 = 0.1

    after_main = base - (base * disc1)

    if ref != "":
        disc2 = 0.05

    after_ref = after_main - (after_main * disc2)

    extra = 200 if pay == "emi" else 0

    final = after_ref + extra

    return {
        "base": base,
        "main_disc": disc1 * 100,
        "ref_disc": disc2 * 100,
        "after_main": round(after_main, 2),
        "after_ref": round(after_ref, 2),
        "extra": extra,
        "final": round(final, 2)
    }


@app.get("/")
def home():
    return {"message": "Welcome to IronFit Gym"}


@app.get("/plans")
def get_plans():
    prices = [p["price"] for p in plans]
    return {
        "data": plans,
        "total": len(plans),
        "min": min(prices),
        "max": max(prices)
    }


@app.get("/plans/summary")
def summary():
    cls = sum(1 for p in plans if p["classes"])
    tr = sum(1 for p in plans if p["trainer"])
    cheap = min(plans, key=lambda x: x["price"])
    exp = max(plans, key=lambda x: x["price"])
    return {
        "total": len(plans),
        "classes": cls,
        "trainer": tr,
        "cheap": cheap,
        "exp": exp
    }

@app.get("/plans/browse")
def browse(
    keyword: str = None,
    classes: bool = None,
    trainer: bool = None,
    sort_by: str = "price",
    order: str = "asc",
    page: int = 1,
    limit: int = 2
):

    res = plans

    if keyword:
        res = [p for p in res if keyword.lower() in p["name"].lower()]

    if classes is not None:
        res = [p for p in res if p["classes"] == classes]

    if trainer is not None:
        res = [p for p in res if p["trainer"] == trainer]

    if sort_by not in ["price", "name", "duration"]:
        raise HTTPException(400, "invalid sort")

    res = sorted(res, key=lambda x: x[sort_by], reverse=(order == "desc"))

    total = len(res)

    start = (page - 1) * limit
    end = start + limit

    total_pages = (total + limit - 1) // limit

    return {
        "data": res[start:end],
        "total": total,
        "page": page,
        "limit": limit,
        "total_pages": total_pages
    }

@app.get("/plans/page")
def page(page: int = 1, limit: int = 2):
    start = (page - 1) * limit
    end = start + limit
    total = len(plans)
    return {
        "data": plans[start:end],
        "total_pages": (total + limit - 1) // limit
    }

@app.get("/plans/sort")
def sort_plans(by: str = "price"):
    if by not in ["price", "name", "duration"]:
        raise HTTPException(400, "invalid")
    return sorted(plans, key=lambda x: x[by])

@app.get("/plans/search")
def search(k: str):
    k = k.lower()
    res = []

    for p in plans:
        if k in p["name"].lower():
            res.append(p)

    if k == "classes":
        res = [p for p in plans if p["classes"]]

    if k == "trainer":
        res = [p for p in plans if p["trainer"]]

    return {"data": res, "total": len(res)}

@app.get("/plans/filter")
def filter_plans(max_price: Optional[int] = None,
                 max_duration: Optional[int] = None,
                 classes: Optional[bool] = None,
                 trainer: Optional[bool] = None):

    res = plans

    if max_price is not None:
        res = [p for p in res if p["price"] <= max_price]

    if max_duration is not None:
        res = [p for p in res if p["duration"] <= max_duration]

    if classes is not None:
        res = [p for p in res if p["classes"] == classes]

    if trainer is not None:
        res = [p for p in res if p["trainer"] == trainer]

    return res

@app.get("/plans/{pid}")
def get_plan(pid: int):
    p = find_plan(pid)
    if not p:
        raise HTTPException(404, "not found")
    return p


@app.get("/memberships")
def get_mem():
    return {"data": memberships, "total": len(memberships)}


@app.post("/memberships")
def create_mem(r: Enroll):
    global membership_id

    p = find_plan(r.plan_id)
    if not p:
        raise HTTPException(404, "plan not found")

    f = fee_calc(p["price"], p["duration"], r.pay, r.ref)

    m = {
        "membership_id": membership_id,
        "member_name": r.name,
        "plan_name": p["name"],
        "duration": p["duration"],
        "monthly_cost": round(f["final"] / p["duration"], 2),
        "total_fee": f["final"],
        "status": "active",
        "breakdown": f
    }

    memberships.append(m)
    membership_id += 1

    return m




@app.post("/plans",status_code=status.HTTP_201_CREATED)
def add_plan(p: NewPlan):
    for x in plans:
        if x["name"].lower() == p.name.lower():
            raise HTTPException(400, "exists")

    new = {
        "id": len(plans) + 1,
        "name": p.name,
        "duration": p.duration,
        "price": p.price,
        "classes": p.classes,
        "trainer": p.trainer
    }

    plans.append(new)
    return new


@app.put("/plans/{pid}")
def update_plan(pid: int,
                price: Optional[int] = None,
                classes: Optional[bool] = None,
                trainer: Optional[bool] = None):

    p = find_plan(pid)
    if not p:
        raise HTTPException(404, "not found")

    if price is not None:
        p["price"] = price
    if classes is not None:
        p["classes"] = classes
    if trainer is not None:
        p["trainer"] = trainer

    return p


@app.delete("/plans/{pid}")
def delete_plan(pid: int):
    for m in memberships:
        if m["plan"] == find_plan(pid)["name"] and m["status"] == "active":
            raise HTTPException(400, "in use")

    for i, p in enumerate(plans):
        if p["id"] == pid:
            plans.pop(i)
            return {"msg": "deleted"}

    raise HTTPException(404, "not found")


@app.post("/classes/book")
def book_class(data: Book):
    global class_counter

    name = data.member_name
    cname = data.class_name
    date = data.class_date

    valid = False

    for m in memberships:
        if m["member_name"] == name and m["status"] == "active":
            for p in plans:
                if p["name"] == m["plan_name"] and p["classes"]:
                    valid = True

    if not valid:
        raise HTTPException(400, "not allowed")

    b = {
        "booking_id": class_counter,
        "member_name": name,
        "class_name": cname,
        "class_date": date
    }

    class_bookings.append(b)
    class_counter += 1

    return b


@app.get("/classes/bookings")
def get_bookings():
    return class_bookings



@app.delete("/classes/cancel/{bid}")
def cancel(bid: int):
    for i, b in enumerate(class_bookings):
        if b["booking_id"] == bid:
            class_bookings.pop(i)
            return {"msg": "cancelled"}
    raise HTTPException(404, "not found")


@app.put("/memberships/{mid}/freeze")
def freeze(mid: int):
    for m in memberships:
        if m["membership_id"] == mid:
            m["status"] = "frozen"
            return m
    raise HTTPException(404, "not found")


@app.put("/memberships/{mid}/reactivate")
def react(mid: int):
    for m in memberships:
        if m["membership_id"] == mid:
            m["status"] = "active"
            return m
    raise HTTPException(404, "not found")




@app.get("/memberships/search")
def mem_search(name: str):
    res = [m for m in memberships if name.lower() in m["member_name"].lower()]
    return res


@app.get("/memberships/sort")
def mem_sort(by: str = "total"):
    return sorted(memberships, key=lambda x: x[by])


@app.get("/memberships/page")
def mem_page(page: int = 1, limit: int = 2):
    start = (page - 1) * limit
    end = start + limit
    total = len(memberships)
    return {
        "data": memberships[start:end],
        "total_pages": (total + limit - 1) // limit
    }


