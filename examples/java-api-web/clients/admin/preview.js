import axios from "axios";

export const preview = () => axios.get("/api/products/42");
