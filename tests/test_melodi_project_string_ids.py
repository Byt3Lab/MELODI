import unittest
import asyncio
from core import Application as Melodi


class TestMelodiProjectStringIDs(unittest.TestCase):

    def test_melodi_project_string_ids_and_kanban_view(self):
        async def run_scenario():
            melodi = Melodi()
            await melodi.build()
            server = melodi.get_server()
            client = server.test_client()

            async with client.session_transaction() as sess:
                sess["user_payload"] = {"user_id": "admin", "username": "admin"}
                sess["user_id"] = "admin"
                sess["lang"] = "fr"

            # 1. Verify GET /admin/melodi_project/board?id=1 loads without Jinja2 loader error
            res_kanban = await client.get("/admin/melodi_project/board?id=1")
            self.assertEqual(res_kanban.status_code, 200)
            html_kanban = await res_kanban.get_data(as_text=True)
            self.assertNotIn("Erreur critique", html_kanban)
            self.assertNotIn("no loader for this environment", html_kanban)
            self.assertIn("kanban-board-canvas", html_kanban)

            # 2. Verify GET /admin/melodi_project/board/table?id=1 loads without error
            res_table = await client.get("/admin/melodi_project/board/table?id=1")
            self.assertEqual(res_table.status_code, 200)
            html_table = await res_table.get_data(as_text=True)
            self.assertNotIn("Erreur critique", html_table)
            self.assertNotIn("no loader for this environment", html_table)

            # 3. Verify API GET /api/melodi_project/boards/detail?id=1
            res_api = await client.get("/api/melodi_project/boards/detail?id=1")
            self.assertEqual(res_api.status_code, 200)
            data_board = (await res_api.get_json()).get("data", {})
            self.assertEqual(data_board.get("id"), "1")
            self.assertIsInstance(data_board.get("id"), str)

            # 4. Verify API Card creation with string IDs
            first_list_id = data_board.get("lists", [])[0]["id"]
            self.assertIsInstance(first_list_id, str)

            res_card = await client.post("/api/melodi_project/cards", json={
                "board_id": "1",
                "list_id": first_list_id,
                "title": "Tâche Test ID String",
                "description": "Validation ID en string",
                "priority": "high",
            })
            self.assertEqual(res_card.status_code, 200)
            created_card = (await res_card.get_json()).get("data", {})
            card_id = created_card.get("id")
            self.assertIsInstance(card_id, str)
            self.assertEqual(created_card.get("board_id"), "1")
            self.assertEqual(created_card.get("list_id"), first_list_id)

            # 5. Verify Card Move with Drag and Drop
            second_list_id = data_board.get("lists", [])[1]["id"]
            res_move = await client.post("/api/melodi_project/cards/move", json={
                "card_id": card_id,
                "target_list_id": second_list_id,
                "new_position": 1500.0,
            })
            self.assertEqual(res_move.status_code, 200)
            move_data = (await res_move.get_json()).get("data", {})
            self.assertEqual(move_data.get("list_id"), second_list_id)

            # 6. Verify Add Comment with string ID
            res_comment = await client.post("/api/melodi_project/cards/comments", json={
                "card_id": card_id,
                "content": "Superbe tâche avec ID string !"
            })
            self.assertEqual(res_comment.status_code, 200)
            com_data = (await res_comment.get_json()).get("data", {})
            self.assertIsInstance(com_data.get("id"), str)
            self.assertEqual(com_data.get("card_id"), card_id)

            # 7. Verify Checklist and items with string IDs
            res_cl = await client.post("/api/melodi_project/cards/checklists", json={
                "card_id": card_id,
                "title": "Checklist de test"
            })
            self.assertEqual(res_cl.status_code, 200)
            cl_data = (await res_cl.get_json()).get("data", {})
            cl_id = cl_data.get("id")
            self.assertIsInstance(cl_id, str)

            res_item = await client.post("/api/melodi_project/cards/checklist-items", json={
                "checklist_id": cl_id,
                "title": "Élément vérifié"
            })
            self.assertEqual(res_item.status_code, 200)
            item_data = (await res_item.get_json()).get("data", {})
            item_id = item_data.get("id")
            self.assertIsInstance(item_id, str)

            # 8. Cleanup card
            res_del = await client.delete(f"/api/melodi_project/cards/detail?id={card_id}")
            self.assertEqual(res_del.status_code, 200)

        asyncio.run(run_scenario())


if __name__ == "__main__":
    unittest.main()
