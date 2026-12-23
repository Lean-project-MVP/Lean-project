const TOKEN_KEY = 'lean_v02_token'

export const getToken = () => localStorage.getItem(TOKEN_KEY)

export const setToken = (token: string) => localStorage.setItem(TOKEN_KEY, token)

export const clearToken = () => {localStorage.removeItem(TOKEN_KEY);localStorage.removeItem("lean_v02_user")}
