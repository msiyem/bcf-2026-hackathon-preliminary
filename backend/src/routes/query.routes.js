import express from "express";
const router = express.Router();
import query from "../controllers/query.controller";

router.post("/query", query);

module.exports = router;
