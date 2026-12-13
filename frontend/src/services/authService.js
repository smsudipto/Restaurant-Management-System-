import api from "./api.js";

const TOKEN_KEY = "authToken";

const authService = {
  async login(credentials) {
    const { data } = await api.post("login/", credentials);
    return data;
  },
  async register(details) {
    const { data } = await api.post("register/", details);
    return data;
  },
  async profile() {
    const { data } = await api.get("profile/");
    return data;
  },
  async logout() {
    await api.post("logout/");
  },
  getToken() {
    return sessionStorage.getItem(TOKEN_KEY);
  },
  saveToken(token) {
    sessionStorage.setItem(TOKEN_KEY, token);
  },
  clearToken() {
    sessionStorage.removeItem(TOKEN_KEY);
  },
};

export default authService;
