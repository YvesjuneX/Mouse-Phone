export type MdnsService = {
  name: string;
  port: number;
  ipv4: string[];
  addresses: string[];
  txt: Record<string, string>;
};

export type MdnsComputer = { name: string; ip: string };

const IPV4 = /^(?:25[0-5]|2[0-4]\d|1?\d?\d)(?:\.(?:25[0-5]|2[0-4]\d|1?\d?\d)){3}$/;

export function computerFromMdnsService(service: MdnsService, port: number): MdnsComputer | null {
  const ip = [...service.ipv4, ...service.addresses].find(address => IPV4.test(address));
  if (!ip || service.port !== port) return null;
  const name = service.txt.name?.trim() || service.name.trim() || 'Ordenador encontrado';
  return { ip, name };
}
