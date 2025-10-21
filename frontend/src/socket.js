import io from 'socket.io-client';

// Tarayıcıda kalıcı bir kullanıcı kimliği oluştur veya al
function getOrCreateUserToken() {
  let token = localStorage.getItem('userToken');
  if (!token) {
    token = Date.now().toString(36) + Math.random().toString(36).substring(2);
    localStorage.setItem('userToken', token);
  }
  return token;
}

const userToken = getOrCreateUserToken();

// Socket'i bu token ile bağlanacak şekilde yapılandır ve export et
export const socket = io({
  transports: ['websocket'],
  autoConnect: false,
  maxHttpBufferSize: 10 * 1024 * 1024,
  query: {
    token: userToken
  }
});