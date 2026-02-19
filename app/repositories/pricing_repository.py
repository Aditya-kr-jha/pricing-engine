from sqlalchemy import distinct, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ProductWeeklyMetric


class PricingRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_available_categories(self) -> list[str]:
        statement = select(distinct(ProductWeeklyMetric.category)).order_by(ProductWeeklyMetric.category.asc())
        result = await self._session.execute(statement)
        return [row[0] for row in result.fetchall()]

    async def get_category_weekly_data(self, category: str) -> list[ProductWeeklyMetric]:
        statement = (
            select(ProductWeeklyMetric)
            .where(ProductWeeklyMetric.category == category)
            .order_by(ProductWeeklyMetric.week_start.asc())
        )
        result = await self._session.execute(statement)
        return list(result.scalars().all())

    async def get_latest_category_observation(self, category: str) -> ProductWeeklyMetric | None:
        statement = (
            select(ProductWeeklyMetric)
            .where(ProductWeeklyMetric.category == category)
            .order_by(ProductWeeklyMetric.week_start.desc())
            .limit(1)
        )
        result = await self._session.execute(statement)
        return result.scalars().first()

