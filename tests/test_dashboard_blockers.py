import unittest

from src.models.dashboard_schemas import (
    DashboardDashboardKPI,
    DashboardDashboardData,
    DashboardRoadmapOverview,
)


class DashboardBlockerSchemaTests(unittest.TestCase):
    def test_unresolved_kpi_values_can_be_null(self):
        kpi = DashboardDashboardKPI(
            daily_quest=None,
            labx_points=0,
            labx_coins=None,
        )

        self.assertIsNone(kpi.daily_quest)
        self.assertIsNone(kpi.labx_coins)

    def test_unresolved_roadmap_readiness_can_be_null(self):
        overview = DashboardRoadmapOverview(
            roadmaps_ready=None,
            total_roadmaps=0,
            assessments_in_progress=0,
            covered_levels=0,
            total_levels=0,
            covered_stages=0,
            total_stages=0,
            stages=[],
        )

        self.assertIsNone(overview.roadmaps_ready)

    def test_success_data_matches_dashboard_hierarchy(self):
        data = DashboardDashboardData.model_validate(
            {
                "kpi": {
                    "daily_quest": None,
                    "labx_points": 0,
                    "labx_coins": None,
                    "global_rank": 1,
                    "domain_rank": 1,
                },
                "project_progression": {
                    "project_id": "a00c6fc8-dc86-41ba-b0b2-fc52a391b790",
                    "project_name": "AI-Based Personal Assistant",
                    "project_details": {
                        "level": 0,
                        "category": "Artificial Intelligence & Machine Learning",
                        "current_stage": None,
                        "next_activity": None,
                    },
                    "overall_progress": {"progress_percentage": 0},
                    "mission_summary": {
                        "completed_missions": 0,
                        "remaining_missions": 0,
                    },
                },
                "roadmap_overview": {
                    "roadmaps_ready": None,
                    "total_roadmaps": 1,
                    "assessments_in_progress": 0,
                    "covered_levels": 0,
                    "total_levels": 0,
                    "covered_stages": 0,
                    "total_stages": 0,
                    "stages": [],
                },
                "achievements": {
                    "badges_earned": 0,
                    "badges_remaining": 19,
                    "progress_percentage": 0,
                    "items": [],
                },
                "events_overview": {
                    "events_list": {
                        "for_you": [],
                        "my_events": [],
                    },
                },
            }
        )

        self.assertEqual(data.project_progression.project_name, "AI-Based Personal Assistant")
        self.assertEqual(data.roadmap_overview.stages, [])
        self.assertEqual(data.achievements.items, [])
        self.assertEqual(data.events_overview.events_list.for_you, [])


if __name__ == "__main__":
    unittest.main()
