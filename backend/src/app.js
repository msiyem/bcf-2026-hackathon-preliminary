import express from "express";
import cors from "cors";
import testRoute from "./routes/test.route.js";
import healthRoute from "./routes/health.routes.js"

const app = express();

// Middlewares
app.use(cors());
app.use(express.json());
app.use(express.urlencoded({ extended: true }));



app.use("/api", testRoute);
app.use("/api",healthRoute);




// Routes
app.get("/", (req, res) => {
  res.send("API is running 🚀");
});

export default app;
