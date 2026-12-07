/** axios 实例 (开发期经 Vite proxy, 生产同源)。 */
import axios from 'axios'

const api = axios.create({ baseURL: '/api', timeout: 15000 })

export default api
