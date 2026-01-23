import express from "express";
import cors from "cors";
import healthRoute from "./routes/health.routes.js"
import queryRoutes from "./routes/query.routes.js"

const app = express();

// Middlewares
app.use(cors());
app.use(express.json());
app.use(express.urlencoded({ extended: true }));


app.use("/api",healthRoute);
app.use("/api", queryRoutes);




// Routes
app.get("/", (req, res) => {
  res.send("API is running 🚀");
});

export default app;
