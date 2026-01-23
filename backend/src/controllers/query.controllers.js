const { pool } = require("../config/db");
const axios = require("axios"); 

async function getSchema() {
  const res = await pool.query(`
    SELECT table_name, column_name
    FROM information_schema.columns
    WHERE table_schema='public';
  `);

  const schema = {};
  res.rows.forEach(row => {
    if (!schema[row.table_name]) schema[row.table_name] = [];
    schema[row.table_name].push(row.column_name);
  });

  return schema;
}

// Generate SQL using LLM
async function generateSQL(llm, question, schema) {
  const schemaSummary = Object.entries(schema)
    .map(([table, cols]) => `${table}(${cols.join(", ")})`)
    .join("\n");

  const prompt = `
You are a SQL expert. Given the following database schema:

${schemaSummary}

Write a single SQL query for the question:
"${question}"

Only return SQL, no explanation.
`;

  const response = await axios.post("https://api.your-llm.com/v1/chat/completions", {
    model: llm,
    messages: [{ role: "user", content: prompt }],
    temperature: 0
  });

  return response.data.choices[0].message.content.trim();
}

// Execute SQL
async function executeSQL(sql) {
  const res = await pool.query(sql);

  if (res.rows.length === 0) return { columns: [], rows: [], result_type: "table" };

  const columns = Object.keys(res.rows[0]);
  const rows = res.rows.map(r => columns.map(c => r[c]));

  let result_type = "table";
  if (rows.length === 1 && columns.length === 1) result_type = "scalar";
  else if (rows.length === 1) result_type = "record";

  return { columns, rows, result_type };
}


exports.query = async (req, res) => {
  try {
    const { question, llm } = req.body;
    if (!question || !llm) return res.status(400).json({ error: "Missing question or llm" });

    const schema = await getSchema();
    const sql = await generateSQL(llm, question, schema);
    const result = await executeSQL(sql);

    res.json({
      question,
      llm,
      result_type: result.result_type,
      columns: result.columns,
      rows: result.rows,
      meta: { row_count: result.rows.length }
    });
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
};
