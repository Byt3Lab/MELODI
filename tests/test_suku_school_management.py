import unittest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import date, datetime

from modules.byt3lab_suku.config import EducationCycles, EvaluationTypes, AttendanceStatus
from modules.byt3lab_suku.models.models import (
    EducationCycleModel,
    AcademicYearModel,
    AcademicPeriodModel,
    GradeLevelModel,
    SchoolClassModel,
    SubjectModel,
    ClassSubjectTeacherModel,
    StudentGuardianModel,
    StudentModel,
    StudentEnrollmentModel,
    AssessmentModel,
    StudentGradeModel,
    StudentAttendanceModel,
    StudentReportCardModel,
    SchoolFeeItemModel,
    StudentPaymentPlanModel,
)
from modules.byt3lab_suku.repositories.suku_repository import SukuRepository
from modules.byt3lab_suku.services.suku_academic_service import SukuAcademicService
from modules.byt3lab_suku.services.suku_attendance_service import SukuAttendanceService
from modules.byt3lab_suku.services.suku_billing_service import SukuBillingService
from modules.byt3lab_suku.services.suku_access_service import SukuAccessService
from modules.byt3lab_suku.controllers.api import SukuAPIController
from modules.byt3lab_suku.controllers.web import SukuWebController
from modules.byt3lab_suku.module import Suku


class TestSukuSchoolManagement(unittest.TestCase):
    """Suite de tests unitaires et d'intégration pour le module de Gestion Scolaire Suku."""

    def setUp(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)

        self.mock_module = MagicMock()
        self.mock_app = MagicMock()
        self.mock_app.db = MagicMock()
        self.mock_app.server = MagicMock()
        self.mock_app.server.app = MagicMock()
        self.mock_app.server.app.debug = False
        self.mock_module.app = self.mock_app

    def tearDown(self):
        self.loop.close()

    # ──────────────────────────────────────────────────────────────────────────
    # 1. CYCLES D'ENSEIGNEMENT (MATERNELLE, PRIMAIRE, SECONDAIRE)
    # ──────────────────────────────────────────────────────────────────────────
    def test_01_education_cycles_and_evaluation_types(self):
        """Vérifie la définition des 3 cycles et leurs modalités d'évaluation."""
        nursery = EducationCycleModel(
            id="cyc-1",
            code=EducationCycles.NURSERY,
            name="Maternelle",
            evaluation_type=EvaluationTypes.SKILLS,
            sequence_order=1,
            description="Apprentissages premiers",
        )
        primary = EducationCycleModel(
            id="cyc-2",
            code=EducationCycles.PRIMARY,
            name="Primaire",
            evaluation_type=EvaluationTypes.HYBRID,
            sequence_order=2,
            description="Apprentissages fondamentaux",
        )
        secondary = EducationCycleModel(
            id="cyc-3",
            code=EducationCycles.SECONDARY,
            name="Secondaire",
            evaluation_type=EvaluationTypes.NUMERIC,
            sequence_order=3,
            description="Collège et Lycée",
        )

        self.assertEqual(nursery.evaluation_type, "skills")
        self.assertEqual(primary.evaluation_type, "hybrid")
        self.assertEqual(secondary.evaluation_type, "numeric")

        dict_nursery = nursery.to_dict()
        self.assertEqual(dict_nursery["code"], "nursery")
        self.assertEqual(dict_nursery["name"], "Maternelle")

    # ──────────────────────────────────────────────────────────────────────────
    # 2. CALCUL DES MOYENNES PONDÉRÉES, RANGS ET DÉLIBÉRATIONS (ACADEMIC SERVICE)
    # ──────────────────────────────────────────────────────────────────────────
    def test_02_academic_service_weighted_averages_and_rankings(self):
        """Vérifie le calcul des moyennes pondérées par coefficients et l'attribution des rangs."""
        async def run_test():
            repo = SukuRepository(self.mock_module)

            # 2 Élèves
            alice_enroll = MagicMock()
            alice_enroll.id = "enr-alice"
            alice_enroll.student_id = "std-alice"

            bob_enroll = MagicMock()
            bob_enroll.id = "enr-bob"
            bob_enroll.student_id = "std-bob"

            repo.get_class_enrollments = AsyncMock(return_value=[alice_enroll, bob_enroll])

            # 2 Matières : Math (coeff 4), Français (coeff 2)
            subj_math = MagicMock()
            subj_math.name = "Mathématiques"
            cs_math = MagicMock()
            cs_math.subject_id = "sub-math"
            cs_math.subject = subj_math
            cs_math.coefficient = 4.0

            subj_fr = MagicMock()
            subj_fr.name = "Français"
            cs_fr = MagicMock()
            cs_fr.subject_id = "sub-fr"
            cs_fr.subject = subj_fr
            cs_fr.coefficient = 2.0

            repo.get_class_subjects = AsyncMock(return_value=[cs_math, cs_fr])

            # 2 Évaluations
            asm_math = MagicMock()
            asm_math.id = "asm-m1"
            asm_math.subject_id = "sub-math"
            asm_math.max_score = 20.0
            asm_math.coefficient = 1.0

            asm_fr = MagicMock()
            asm_fr.id = "asm-f1"
            asm_fr.subject_id = "sub-fr"
            asm_fr.max_score = 20.0
            asm_fr.coefficient = 1.0

            repo.get_assessments = AsyncMock(return_value=[asm_math, asm_fr])

            # Notes :
            # Alice : Math = 18/20, Français = 15/20 -> Moyenne = (18*4 + 15*2) / 6 = 102/6 = 17.0
            # Bob   : Math = 10/20, Français = 8/20  -> Moyenne = (10*4 + 8*2)  / 6 = 56/6  = 9.33
            g_alice_math = MagicMock(student_id="std-alice", score=18.0, is_absent=False, is_exempt=False)
            g_bob_math = MagicMock(student_id="std-bob", score=10.0, is_absent=False, is_exempt=False)

            g_alice_fr = MagicMock(student_id="std-alice", score=15.0, is_absent=False, is_exempt=False)
            g_bob_fr = MagicMock(student_id="std-bob", score=8.0, is_absent=False, is_exempt=False)

            async def mock_get_grades(asm_id):
                if asm_id == "asm-m1":
                    return [g_alice_math, g_bob_math]
                elif asm_id == "asm-f1":
                    return [g_alice_fr, g_bob_fr]
                return []

            repo.get_grades_for_assessment = AsyncMock(side_effect=mock_get_grades)
            repo.get_student_attendances = AsyncMock(return_value=[])

            # Mock sauvegarde bulletin
            saved_cards = []
            async def mock_save_rc(data):
                mock_rc = MagicMock()
                mock_rc.to_dict.return_value = data
                saved_cards.append(data)
                return mock_rc

            repo.save_report_card = AsyncMock(side_effect=mock_save_rc)

            service = SukuAcademicService(repo)
            results = await service.calculate_and_generate_report_cards("cls-1", "per-1")

            self.assertEqual(len(results), 2)

            # Alice doit être 1ère
            alice_res = next(r for r in results if r["student_id"] == "std-alice")
            self.assertEqual(alice_res["overall_average"], 17.0)
            self.assertEqual(alice_res["class_rank"], 1)
            self.assertIn("Félicitations", alice_res["council_decision"])

            # Bob doit être 2ème
            bob_res = next(r for r in results if r["student_id"] == "std-bob")
            self.assertEqual(bob_res["overall_average"], 9.33)
            self.assertEqual(bob_res["class_rank"], 2)
            self.assertIn("Avertissement", bob_res["council_decision"])

            # Statistiques globales
            self.assertEqual(alice_res["class_average"], 13.16)
            self.assertEqual(alice_res["max_average"], 17.0)
            self.assertEqual(alice_res["min_average"], 9.33)

        self.loop.run_until_complete(run_test())

    # ──────────────────────────────────────────────────────────────────────────
    # 3. SERVICE DES PRÉSENCES ET D'ASSIDUITÉ (ATTENDANCE SERVICE)
    # ──────────────────────────────────────────────────────────────────────────
    def test_03_attendance_service_summary_and_batch_roll_call(self):
        """Vérifie le calcul du taux de présence et la validation d'appel."""
        async def run_test():
            repo = SukuRepository(self.mock_module)

            att_1 = MagicMock(status=AttendanceStatus.PRESENT, to_dict=lambda: {"status": "present"})
            att_2 = MagicMock(status=AttendanceStatus.PRESENT, to_dict=lambda: {"status": "present"})
            att_3 = MagicMock(status=AttendanceStatus.ABSENT, justified_at=None, to_dict=lambda: {"status": "absent"})
            att_4 = MagicMock(status=AttendanceStatus.LATE, to_dict=lambda: {"status": "late"})

            repo.get_student_attendances = AsyncMock(return_value=[att_1, att_2, att_3, att_4])

            service = SukuAttendanceService(repo)
            summary = await service.get_student_attendance_summary("std-1")

            self.assertEqual(summary["total_records"], 4)
            self.assertEqual(summary["present_count"], 2)
            self.assertEqual(summary["absent_count"], 1)
            self.assertEqual(summary["late_count"], 1)
            self.assertEqual(summary["attendance_rate"], 50.0)

            # Test enregistrement feuille d'appel
            mock_marked = MagicMock()
            mock_marked.to_dict.return_value = {"student_id": "std-1", "status": "present"}
            repo.mark_attendance = AsyncMock(return_value=mock_marked)

            saved = await service.save_class_roll_call(
                class_id="cls-1",
                target_date=date.today(),
                time_slot="morning",
                attendance_records=[{"student_id": "std-1", "status": "present"}]
            )
            self.assertEqual(len(saved), 1)
            repo.mark_attendance.assert_called_once()

        self.loop.run_until_complete(run_test())

    # ──────────────────────────────────────────────────────────────────────────
    # 4. SERVICE DE FACTURATION SCOLAIRE (BILLING SERVICE)
    # ──────────────────────────────────────────────────────────────────────────
    def test_04_billing_service_guardian_financial_summary(self):
        """Vérifie le récapitulatif financier du tuteur et ses échéanciers."""
        async def run_test():
            repo = SukuRepository(self.mock_module)

            plan_1 = MagicMock(amount_due=50000.0, status="paid", due_date=date(2026, 10, 1), to_dict=lambda: {"amount_due": 50000.0})
            plan_2 = MagicMock(amount_due=75000.0, status="pending", due_date=date(2027, 1, 15), to_dict=lambda: {"amount_due": 75000.0})

            repo.get_payment_plans = AsyncMock(return_value=[plan_1, plan_2])

            service = SukuBillingService(repo)
            fin = await service.get_guardian_financial_summary("grd-1")

            self.assertEqual(fin["total_due"], 125000.0)
            self.assertEqual(fin["total_paid"], 50000.0)
            self.assertEqual(fin["total_pending"], 75000.0)
            self.assertEqual(fin["next_deadline"], "2027-01-15")

        self.loop.run_until_complete(run_test())

    # ──────────────────────────────────────────────────────────────────────────
    # 5. CODES D'ACCÈS / INVITATION UTILISATEURS (ACCESS SERVICE)
    # ──────────────────────────────────────────────────────────────────────────
    def test_05_access_codes_invitation_and_linking(self):
        """Vérifie la génération du code d'accès et la liaison de compte."""
        async def run_test():
            repo = SukuRepository(self.mock_module)
            repo.create_access_code = AsyncMock(return_value="SUKU-ABC12345")
            repo.verify_and_consume_access_code = AsyncMock(return_value={"target_type": "guardian", "target_id": "grd-1"})

            service = SukuAccessService(repo)
            code = await service.generate_invitation_code("guardian", "grd-1")
            self.assertTrue(code.startswith("SUKU-"))

            linked = await service.link_user_account(code, "usr-user1")
            self.assertIsNotNone(linked)
            self.assertEqual(linked["target_type"], "guardian")

        self.loop.run_until_complete(run_test())

    # ──────────────────────────────────────────────────────────────────────────
    # 6. CONTRÔLEURS API REST (SUKU API CONTROLLER)
    # ──────────────────────────────────────────────────────────────────────────
    def test_06_api_controller_cycles_and_students(self):
        """Vérifie les endpoints REST JSON pour MelodiJS."""
        async def run_test():
            req = MagicMock()
            req.module = self.mock_module
            req.query = {}
            req.params = {}
            req.get_json = lambda: {}

            resp = MagicMock()
            resp.render_json = lambda data, status_code=200: (data, status_code)

            # Mock Repository
            with patch("modules.byt3lab_suku.controllers.api.SukuRepository") as MockRepoCls:
                mock_repo = MockRepoCls.return_value
                mock_repo.seed_default_cycles_if_empty = AsyncMock()
                mock_cycle = MagicMock(to_dict=lambda: {"code": "nursery", "name": "Maternelle"})
                mock_repo.get_all_cycles = AsyncMock(return_value=[mock_cycle])

                # 1. GET /cycles
                res_cyc, status_cyc = await SukuAPIController.get_cycles(req, resp)
                self.assertEqual(status_cyc, 200)
                self.assertTrue(res_cyc["success"])
                self.assertEqual(res_cyc["cycles"][0]["code"], "nursery")

                # 2. GET /students
                mock_st = MagicMock(to_dict=lambda: {
                    "id": "st-1",
                    "first_name": "Lucas",
                    "last_name": "Dupont",
                    "registration_number": "SUKU-NUR26-0001",
                    "cycle_code": "nursery",
                })
                mock_repo.get_all_students = AsyncMock(return_value=[mock_st])

                res_st, status_st = await SukuAPIController.get_students(req, resp)
                self.assertEqual(status_st, 200)
                self.assertEqual(len(res_st["students"]), 1)
                self.assertEqual(res_st["students"][0]["registration_number"], "SUKU-NUR26-0001")

        self.loop.run_until_complete(run_test())

    # ──────────────────────────────────────────────────────────────────────────
    # 7. CONTRÔLEURS WEB & RENDU DES PAGES HTML
    # ──────────────────────────────────────────────────────────────────────────
    def test_07_web_controller_pages_rendering(self):
        """Vérifie que les contrôleurs Web construisent correctement les composants et layouts."""
        async def run_test():
            req = MagicMock()
            req.module = self.mock_module
            resp = MagicMock()
            resp.render_page = AsyncMock(return_value="<html>RENDERED_PAGE</html>")

            # 1. Dashboard Admin
            page_dash = await SukuWebController.dashboard(req, resp)
            self.assertEqual(page_dash, "<html>RENDERED_PAGE</html>")

            # 2. Portail Professeur
            page_prof = await SukuWebController.portal_teacher(req, resp)
            self.assertEqual(page_prof, "<html>RENDERED_PAGE</html>")

            # 3. Portail Parent
            page_par = await SukuWebController.portal_guardian(req, resp)
            self.assertEqual(page_par, "<html>RENDERED_PAGE</html>")

            # 4. Portail Élève
            page_eleve = await SukuWebController.portal_student(req, resp)
            self.assertEqual(page_eleve, "<html>RENDERED_PAGE</html>")

        self.loop.run_until_complete(run_test())

    # ──────────────────────────────────────────────────────────────────────────
    # 8. CYCLE DE VIE DU MODULE, ACTIONS & NAVIGATION
    # ──────────────────────────────────────────────────────────────────────────
    def test_08_module_lifecycle_and_navigation(self):
        """Vérifie le chargement du module, ses permissions et sa navigation."""
        async def run_test():
            mod = Suku(name="byt3lab_suku", router_name="suku")
            mod.app = self.mock_app
            mod.admin_router = MagicMock()
            mod.api_admin_router = MagicMock()
            mod.register_navigation = MagicMock()
            mod.add_action = MagicMock()

            await mod.load()

            # Vérifier permissions
            perm_ids = [p.id for p in mod.permissions]
            self.assertTrue(any("suku:read" in pid for pid in perm_ids))
            self.assertTrue(any("suku:write" in pid for pid in perm_ids))
            self.assertTrue(any("suku:finance" in pid for pid in perm_ids))
            self.assertTrue(any("suku:teacher" in pid for pid in perm_ids))
            self.assertTrue(any("suku:student" in pid for pid in perm_ids))
            self.assertTrue(any("suku:guardian" in pid for pid in perm_ids))

            # Vérifier actions enregistrées
            mod.add_action.assert_any_call("get_student_info", mod.action_get_student_info)
            mod.add_action.assert_any_call("get_guardian_summary", mod.action_get_guardian_summary)

            # Vérifier navigation
            mod.register_navigation.assert_called_once()
            nav_call = mod.register_navigation.call_args[1]
            self.assertEqual(nav_call["id"], "suku_root")
            self.assertEqual(len(nav_call["children"]), 10)

        self.loop.run_until_complete(run_test())


if __name__ == "__main__":
    unittest.main()
