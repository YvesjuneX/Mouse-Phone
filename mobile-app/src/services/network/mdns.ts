import type { Service } from 'react-native-zeroconf';

import { DESKTOP_PORT } from '../../config/constants';
import { computerFromMdnsService, type MdnsComputer } from './mdnsComputer';

const SERVICE_TYPE = 'mousephone';
const SERVICE_DOMAIN = 'local.';

type ZeroconfClient = {
  on(event: 'resolved' | 'error', listener: (value: Service | Error) => void): void;
  scan(options: { type: string; protocol: string; domain: string }): void;
  stop(): void;
  removeAllListeners(): void;
};

function createZeroconfClient(): ZeroconfClient {
  // Se carga bajo demanda para que Expo Go pueda abrir la aplicación aunque no
  // incluya el módulo nativo. Las compilaciones EAS sí lo incorporan.
  const Zeroconf = require('react-native-zeroconf').default;
  return new Zeroconf();
}

export function discoverMdnsComputers(
  onFound: (computer: MdnsComputer) => void,
  timeoutMs = 2_500,
  createClient = createZeroconfClient,
): Promise<number> {
  return new Promise((resolve, reject) => {
    let client: ZeroconfClient;
    let finished = false;
    let found = 0;
    const seen = new Set<string>();

    const finish = () => {
      if (finished) return;
      finished = true;
      clearTimeout(timer);
      client.stop();
      client.removeAllListeners();
      resolve(found);
    };
    const timer = setTimeout(finish, timeoutMs);

    try {
      client = createClient();
      client.on('resolved', (value) => {
        const computer = computerFromMdnsService(value as Service, DESKTOP_PORT);
        if (!computer || seen.has(computer.ip)) return;
        seen.add(computer.ip);
        found += 1;
        onFound(computer);
      });
      // Los errores al resolver un servicio ajeno no deben cancelar la búsqueda.
      client.on('error', () => undefined);
      client.scan({ type: SERVICE_TYPE, protocol: 'tcp', domain: SERVICE_DOMAIN });
    } catch (error) {
      clearTimeout(timer);
      finished = true;
      reject(new Error('El descubrimiento local no está disponible en esta instalación. Añade el ordenador por IP o usa el APK de Mouse Phone.', { cause: error }));
    }
  });
}
