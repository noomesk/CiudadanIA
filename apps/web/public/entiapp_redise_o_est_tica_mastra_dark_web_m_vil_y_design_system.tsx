import React, { useState, useEffect, useCallback } from 'react';
import {
  Mic,
  ArrowUpRight,
  ArrowRight,
  ArrowLeft,
  Volume2,
  Square,
  AlertCircle,
  CheckCircle2,
  CircleDot,
  FlaskConical,
  Percent,
  Database,
  Pill,
  Wallet,
  Home,
  Users,
  VolumeX,
  ShieldAlert,
  HelpCircle,
  MapPin,
  Printer,
  Share2,
  Download,
  Phone,
  WifiOff,
  Check,
  ChevronDown,
  Building2,
  Scale,
  Sliders,
  Sparkles,
  FileText,
  Eye,
  Keyboard
} from 'lucide-react';

/**
 * ENTIAPP — "¿A qué puerta toco?"
 * Rediseño completo inspirado 100% en la estética Mastra Dark:
 * - Fondo negro profundo (#080809), tarjetas elevadas (#121215 / #16161A) con borde sutil white/10
 * - Pestaña superior colgante ámbar (#F3A853) con curvas invertidas bajo el navbar
 * - Tipografía geométrica blanca con acento verde neón (#22C55E) en palabras clave
 * - Botones píldora (rounded-full): primario plateado (#E4E4E7) y secundario oscuro con flecha ↗
 * - Filas de evaluación/certeza jurídica con alertas en carmesí oscuro translúcido (#3B181A / #F87171)
 */

// ============================================================================
// 1. CASOS JURÍDICOS REALES DE COLOMBIA (LEGALAPP + CHROMADB HYBRID RAG)
// ============================================================================
const LEGAL_CASES = {
  medicamentos: {
    id: 'medicamentos',
    badge: 'Salud • EPS',
    certainty: 100,
    certaintyColor: '#FFFFFF',
    isLowCertainty: false,
    topicLabel: 'No me entregan mis medicamentos',
    question: '¿Quién debía entregarle los medicamentos formulados?',
    options: [
      { id: 'eps', label: 'Mi EPS o dispensario asignado', sub: 'Fórmula vigente pendiente hace más de 48 horas' },
      { id: 'farmacia', label: 'Una droguería o farmacia externa', sub: 'Me entregaron la caja incompleta' },
      { id: 'hospital', label: 'Un hospital o clínica tras urgencias', sub: 'Salida hospitalaria sin tratamiento' },
      { id: 'nose', label: 'No estoy seguro(a)', sub: 'Solo tengo la orden médica en papel' },
    ],
    facts: [
      'Cuenta con fórmula médica vigente expedida por médico tratante.',
      'Han pasado más de 48 horas sin entrega completa del medicamento.',
      'Certeza normativa verificada en LegalApp + Ley Estatutaria de Salud.',
    ],
    routeHeadline: 'Acuda primero a su EPS; si en 48h no cumplen, reclame ante Supersalud o Personería.',
    voiceSummary:
      'Su ruta verificada tiene certeza del cien por ciento. Primero: radique la solicitud de entrega inmediata en su EPS; la ley obliga a entregar medicamentos pendientes en máximo cuarenta y ocho horas. Segundo: si incumplen, llame gratis a la Superintendencia de Salud. Tercero: si su salud corre peligro urgente, acuda sin costo a la Personería Municipal para presentar una Acción de Tutela.',
    priorStep: {
      type: 'warning',
      title: 'Antes de seguir: exija tirilla de "pendiente" o número de radicado',
      text: 'En la ventanilla de la farmacia deben sellarle la orden como "pendiente" con fecha y hora (Resolución 1604 de 2013). Si se niegan o es urgente para su vida, acuda directo a la Personería sin esperar.',
    },
    authorities: [
      {
        num: '01',
        score: '100%',
        scoreColor: '#34D399',
        entity: 'Oficina de Atención al Usuario de su EPS',
        purpose: 'Exigir entrega en domicilio o ventanilla prioritaria en máximo 48 horas.',
        norm: 'Ley Estatutaria 1751 de 2015 (Art. 10) y Resolución 1604 de 2013.',
        whyCompetent: 'Es la entidad legalmente obligada a garantizar la continuidad del tratamiento sin trámites adicionales.',
        where: 'Ventanilla preferencial adulto mayor de su EPS o línea gratuita.',
        bring: 'Cédula original y fórmula médica vigente.',
      },
      {
        num: '02',
        score: '98.2%',
        scoreColor: '#38BDF8',
        entity: 'Superintendencia Nacional de Salud (Supersalud)',
        purpose: 'Ordenar medida inmediata de entrega y sancionar la demora de la EPS.',
        norm: 'Ley 1122 de 2007 y Decreto 1080 de 2021.',
        whyCompetent: 'Autoridad nacional que inspecciona, vigila y obliga a las EPS ante barreras de acceso.',
        where: 'Línea gratuita 01 8000 513 700 o enlace Supersalud en su Alcaldía.',
        bring: 'Nombre de la EPS, foto de la fórmula y radicado de queja si lo tiene.',
      },
      {
        num: '03',
        score: '100%',
        scoreColor: '#C084FC',
        entity: 'Personería Municipal / Juez de la República (Acción de Tutela)',
        purpose: 'Proteger de inmediato su derecho fundamental a la salud y a la vida.',
        norm: 'Artículo 86 de la Constitución Política de Colombia.',
        whyCompetent: 'En la Personería le redactan gratis la tutela sin abogado; el juez falla con prioridad.',
        where: 'Personería de su municipio o ciudad (atención gratuita).',
        bring: 'Cédula, copia de fórmula médica e historia clínica básica.',
      },
    ],
    checklist: [
      { id: 'm1', label: 'Cédula de ciudadanía original', checked: true },
      { id: 'm2', label: 'Fórmula médica vigente (legible)', checked: true },
      { id: 'm3', label: 'Resumen de historia clínica reciente', checked: false },
      { id: 'm4', label: 'Tirilla o sello de medicamento pendiente', checked: false },
    ],
    office: {
      name: 'Personería de Bogotá — Centro de Atención a la Comunidad',
      address: 'Carrera 7 # 21-24, Piso 1 (Acceso nivel calle sin escalones)',
      hours: 'Lunes a viernes • 7:00 a. m. – 4:00 p. m.',
      region: 'Bogotá D.C.',
    },
    source: 'LegalApp (MinJusticia) + Colección ChromaDB Ley 1751/2015 • Actualizado 12 dic 2026',
  },

  alimentos: {
    id: 'alimentos',
    badge: 'Familia • 2 Vías Concurrentes',
    certainty: 98.2,
    certaintyColor: '#38BDF8',
    isLowCertainty: false,
    topicLabel: 'Cuota de alimentos incumplida',
    question: '¿Ya existe un acta de conciliación o sentencia firmada con el valor de la cuota?',
    options: [
      { id: 'acta_si', label: 'Sí, está firmada y dejaron de pagar', sub: 'Tengo acta de Comisaría, ICBF o Juzgado' },
      { id: 'acta_parcial', label: 'Paga incompleto o sin los aumentos anuales', sub: 'Deuda acumulada de varios meses' },
      { id: 'acta_no', label: 'No, solo fue un acuerdo verbal', sub: 'Requiere paso obligatorio previo de conciliación' },
      { id: 'acta_duda', label: 'Se perdió el papel o no estoy seguro(a)', sub: 'Necesito orientación documental' },
    ],
    facts: [
      'Existe obligación alimentaria previamente fijada en documento oficial.',
      'Incumplimiento reiterado en el pago mensual.',
      'Competencia concurrente detectada: mostramos AMBAS autoridades sin asesorar.',
    ],
    routeHeadline: 'Dos puertas competentes: Juzgado de Familia (cobrar dinero) o Fiscalía (denuncia penal). Usted elige.',
    voiceSummary:
      'Para el incumplimiento de una cuota ya fijada existen dos autoridades igualmente competentes en Colombia. Nosotros le explicamos ambas sin decidir por usted. Primera puerta: Juzgado de Familia, mediante proceso ejecutivo, si su objetivo es cobrar la deuda y embargar salarios o bienes. Segunda puerta: Fiscalía General de la Nación, si su objetivo es denunciar el delito penal de inasistencia alimentaria. Puede acudir a una o a las dos.',
    priorStep: {
      type: 'warning',
      title: 'Paso previo obligatorio (Requisito de procedibilidad) si NO tiene acta firmada',
      text: 'Si el acuerdo fue solo de palabra, NO puede ir directo al juez ni a Fiscalía. Primero debe citar a conciliación gratuita en Comisaría de Familia, ICBF o Centro de Conciliación (Ley 2220 de 2022).',
    },
    authorities: [
      {
        num: '01',
        score: '100%',
        scoreColor: '#34D399',
        entity: 'Opción A — Juzgado de Familia (Proceso Ejecutivo de Alimentos)',
        purpose: 'Perseguir el pago del dinero adeudado mediante orden judicial y embargo de sueldo o cuentas.',
        norm: 'Art. 422 Código General del Proceso (Ley 1564/2012) y Art. 129 Ley 1098/2006.',
        whyCompetent: 'El juez ejecuta el acta firmada para obligar patrimonialmente al deudor a ponerse al día.',
        where: 'Consultorio Jurídico gratuito o Defensoría del Pueblo para radicar la demanda.',
        bring: 'Primera copia auténtica del acta o sentencia, registro civil y cuenta de meses debidos.',
      },
      {
        num: '02',
        score: '98.2%',
        scoreColor: '#38BDF8',
        entity: 'Opción B — Fiscalía General de la Nación (Denuncia Penal)',
        purpose: 'Investigar y sancionar penalmente el delito de sustraerse sin justa causa al pago de alimentos.',
        norm: 'Artículo 233 del Código Penal Colombiano (Ley 599 de 2000).',
        whyCompetent: 'La Fiscalía persigue el delito (que puede llevar a sanción penal), distinto al cobro civil.',
        where: 'Sala de Atención al Usuario (SAU) o URI de la Fiscalía. No requiere abogado.',
        bring: 'Cédula, registro civil de parentesco, copia del acta de cuota y dirección del denunciado.',
      },
    ],
    checklist: [
      { id: 'a1', label: 'Cédula de ciudadanía original', checked: true },
      { id: 'a2', label: 'Acta de conciliación o sentencia que fijó la cuota', checked: true },
      { id: 'a3', label: 'Registro civil que acredite parentesco', checked: false },
      { id: 'a4', label: 'Relación mes a mes de los pagos incumplidos', checked: false },
    ],
    office: {
      name: 'Casa de Justicia / Centro de Atención Fiscalía (CAF)',
      address: 'Calle 19 # 27-09, Módulo de Familia Piso 1',
      hours: 'Lunes a viernes • 8:00 a. m. – 5:00 p. m.',
      region: 'Bogotá D.C.',
    },
    source: 'LegalApp (MinJusticia) + Código General del Proceso / Código Penal • Actualizado 12 dic 2026',
  },

  incertidumbre: {
    id: 'incertidumbre',
    badge: 'Baja Certeza • Remisión Humana',
    certainty: 62,
    certaintyColor: '#F87171',
    isLowCertainty: true,
    topicLabel: 'Herencia sin escrituras y muro de vecino',
    question: '¿El terreno tiene escritura pública registrada a nombre de los herederos?',
    options: [
      { id: 'sin_sucesion', label: 'No, mi padre falleció y nunca hicimos sucesión', sub: 'Además el vecino corrió la cerca hace 12 años' },
      { id: 'promesa', label: 'Solo tenemos una carta venta o promesa antigua', sub: 'Documento privado sin registro notarial' },
      { id: 'varios', label: 'Viven tres hermanos y no están de acuerdo', sub: 'Conflicto civil y sucesoral cruzado' },
      { id: 'nose_predio', label: 'No conozco el certificado de tradición', sub: 'Falta información registral clave' },
    ],
    facts: [
      'Confluyen 3 figuras jurídicas: sucesión ilíquida, posesión (>10 años) y linderos.',
      'Puntaje de similitud RAG: 62% (inferior al umbral seguro de certeza del 78%).',
      'Activada regla de abstención responsable: prohibido adivinar entidad.',
    ],
    routeHeadline: 'Umbral de certeza insuficiente (62%). Remitimos a revisión presencial gratuita en Personería o Consultorio Jurídico.',
    voiceSummary:
      'Atención transparente: su caso combina una herencia sin sucesión con un problema de linderos de hace más de diez años. Con un sesenta y dos por ciento de certeza, nuestro sistema no adivina ni improvisa leyes para no hacerle perder el viaje. Lo remitimos directamente a un abogado gratuito en el Consultorio Jurídico o la Personería Municipal para que revise sus papeles en persona.',
    priorStep: {
      type: 'crimson',
      title: 'Alerta de abstención jurídica (Score 62% < Umbral 78%)',
      text: 'Enviar a usted hoy a una Inspección de Policía podría fallar por prescripción o falta de titularidad en el certificado de tradición. Un abogado humano gratuito debe revisar sus documentos físicos primero.',
    },
    authorities: [
      {
        num: '01',
        score: '62% • Remisión',
        scoreColor: '#F87171',
        isAlertRow: true,
        entity: 'Consultorio Jurídico Universitario / Personería Municipal',
        purpose: 'Revisión presencial gratuita de escrituras, fechas de posesión y apertura de sucesión.',
        norm: 'Ley 2113 de 2021 (Consultorios Jurídicos) y Art. 118 Constitución Política.',
        whyCompetent: 'Cuando no hay certeza documental, la ley dispone orientación jurídica humana gratuita para definir si procede Notaría, Juez Civil o Alcaldía.',
        where: 'Consultorio Jurídico certificado por MinJusticia o Personería de su localidad.',
        bring: 'Certificado de tradición y libertad (si lo tiene), recibo predial, registro de defunción y promesas.',
      },
    ],
    checklist: [
      { id: 'i1', label: 'Cédula de ciudadanía original', checked: true },
      { id: 'i2', label: 'Último recibo de impuesto predial o servicios públicos', checked: true },
      { id: 'i3', label: 'Certificado de tradición y libertad (si cuenta con él)', checked: false },
      { id: 'i4', label: 'Cualquier carta venta, escritura antigua o registro civil', checked: false },
    ],
    office: {
      name: 'Red de Consultorios Jurídicos MinJusticia / Personería Local',
      address: 'Carrera 7 # 21-24 / Atención gratuita con revisión de documentos',
      hours: 'Lunes a viernes • 8:00 a. m. – 4:00 p. m.',
      region: 'Nacional / Bogotá',
    },
    source: 'Protocolo de Abstención Segura EntiApp + Ley 2113 de 2021 • Actualizado 12 dic 2026',
  },
};

const QUICK_SITUATIONS = [
  { id: 's1', label: 'No me entregan mis medicamentos', tag: '100% certeza', icon: Pill, caseKey: 'medicamentos' },
  { id: 's2', label: 'Cuota de alimentos (2 autoridades)', tag: '98.2% certeza', icon: Users, caseKey: 'alimentos' },
  { id: 's3', label: 'Herencia sin escrituras / linderos', tag: '62% • Remisión', icon: AlertCircle, caseKey: 'incertidumbre', isCrimson: true },
  { id: 's4', label: 'Me deben dinero o salario', tag: 'LegalApp', icon: Wallet, caseKey: 'alimentos' },
  { id: 's5', label: 'Problema con contrato de arriendo', tag: 'LegalApp', icon: Home, caseKey: 'medicamentos' },
  { id: 's6', label: 'Violencia o riesgo en casa (Urgente)', tag: 'Línea 123 / 155', icon: ShieldAlert, isEmergency: true },
];

// ============================================================================
// 2. COMPONENTES VISUALES DE FIRMA MASTRA (MAPAS VECTORIALES DARK)
// ============================================================================
const DarkStreetMapSVG = ({ highContrast }) => (
  <svg
    viewBox="0 0 340 136"
    className="w-full h-32 rounded-xl block"
    role="img"
    aria-label="Mapa oscuro esquemático de ubicación de sede pública"
  >
    <rect width="340" height="136" fill={highContrast ? '#000000' : '#0B0B0D'} />
    <g stroke={highContrast ? '#FFFFFF' : '#27272A'} strokeWidth="1.5" fill="none">
      <rect x="14" y="14" width="82" height="42" rx="6" />
      <rect x="114" y="14" width="104" height="42" rx="6" />
      <rect x="236" y="14" width="90" height="42" rx="6" />
      <rect x="14" y="76" width="82" height="46" rx="6" />
      <rect x="114" y="76" width="104" height="46" rx="6" />
      <rect x="236" y="76" width="90" height="46" rx="6" />
    </g>
    {/* Ruta activa en verde neón / ámbar */}
    <path
      d="M 32 124 L 105 124 L 105 66 L 176 66"
      fill="none"
      stroke="#22C55E"
      strokeWidth="2.5"
      strokeDasharray="5 4"
    />
    <text x="18" y="69" fill="#A1A1AA" fontSize="9" fontFamily="sans-serif" fontWeight="700">
      CALLE 21
    </text>
    <circle cx="176" cy="66" r="11" fill="rgba(34,197,94,0.2)" />
    <circle cx="176" cy="66" r="5" fill="#22C55E" />
    <rect x="192" y="54" width="88" height="22" rx="11" fill="#18181B" stroke="rgba(255,255,255,0.18)" />
    <text x="203" y="68" fill="#FFFFFF" fontSize="9.5" fontFamily="sans-serif" fontWeight="700">
      Sede Oficial
    </text>
  </svg>
);

const DarkColombiaMapSVG = () => (
  <svg
    viewBox="0 0 260 300"
    className="w-full max-w-[230px] mx-auto block"
    role="img"
    aria-label="Mapa oscuro por regiones de Colombia"
  >
    {/* Caribe */}
    <polygon
      points="80,24 142,16 158,52 122,78 74,70"
      fill="#1C1C21"
      stroke="rgba(255,255,255,0.22)"
      strokeWidth="1.5"
    />
    {/* Pacífica */}
    <polygon
      points="52,86 78,78 86,174 52,194 44,132"
      fill="#16161A"
      stroke="rgba(255,255,255,0.18)"
      strokeWidth="1.5"
    />
    {/* Andina (Resaltada en verde esmeralda translúcido) */}
    <polygon
      points="78,78 140,68 154,148 112,190 86,174"
      fill="rgba(34, 197, 94, 0.18)"
      stroke="#22C55E"
      strokeWidth="1.8"
    />
    {/* Orinoquía */}
    <polygon
      points="140,68 216,90 222,158 154,148"
      fill="#141417"
      stroke="rgba(255,255,255,0.16)"
      strokeWidth="1.5"
    />
    {/* Amazonía */}
    <polygon
      points="86,174 154,148 222,158 196,256 148,276 102,222"
      fill="rgba(127, 29, 29, 0.32)"
      stroke="rgba(248, 113, 113, 0.45)"
      strokeWidth="1.5"
    />
    <circle cx="116" cy="126" r="5" fill="#22C55E" />
    <text x="92" y="52" fill="#D4D4D8" fontSize="9" fontWeight="700">CARIBE</text>
    <text x="95" y="116" fill="#FFFFFF" fontSize="10" fontWeight="800">ANDINA</text>
    <text x="160" y="120" fill="#A1A1AA" fontSize="8.5" fontWeight="600">ORINOQUÍA</text>
    <text x="126" y="216" fill="#F87171" fontSize="8.5" fontWeight="700">AMAZONÍA</text>
  </svg>
);

// ============================================================================
// 3. COMPONENTE PRINCIPAL ENTIAPP (MASTRA DARK EDITION)
// ============================================================================
export default function App() {
  // Modo general: 'web' (W1-W8), 'mobile' (M1-M7 en 390x844), 'system' (Design System & JSON Contract)
  const [viewMode, setViewMode] = useState('web');
  const [webScreen, setWebScreen] = useState('W1');
  const [mobileScreen, setMobileScreen] = useState('M1');

  // Accesibilidad tercera edad
  const [fontStep, setFontStep] = useState(1); // 0: 16px, 1: 18px, 2: 20px, 3: 23px
  const fontScalePx = [16, 18, 20, 23][fontStep];
  const [highContrast, setHighContrast] = useState(false);
  const [voiceRate, setVoiceRate] = useState(0.92);
  const [simpleWords, setSimpleWords] = useState(true);
  const [isSpeaking, setIsSpeaking] = useState(false);

  // Estado jurídico y conversacional
  const [caseKey, setCaseKey] = useState('medicamentos');
  const activeCase = LEGAL_CASES[caseKey];
  const [selectedOptionId, setSelectedOptionId] = useState(LEGAL_CASES.medicamentos.options[0].id);
  const [customInput, setCustomInput] = useState('');
  const [facts, setFacts] = useState(LEGAL_CASES.medicamentos.facts);
  const [editingFactIndex, setEditingFactIndex] = useState(null);
  const [checklist, setChecklist] = useState(LEGAL_CASES.medicamentos.checklist);

  // Estado de escucha por voz en vivo
  const [isListening, setIsListening] = useState(false);
  const [transcriptIndex, setTranscriptIndex] = useState(0);
  const [activeLayerTab, setActiveLayerTab] = useState('experimentos'); // Tarjeta flotante Mastra en W1
  const [openFaq, setOpenFaq] = useState(0);
  const [obsRegion, setObsRegion] = useState('Todas las regiones');
  const [toast, setToast] = useState('');

  const livePhrases =
    caseKey === 'alimentos'
      ? [
          'Buenas tardes, necesito saber a dónde ir',
          'porque firmamos un acta de alimentos',
          'en comisaría de familia y ya',
          'cumplió cinco meses sin dar la cuota.',
        ]
      : caseKey === 'incertidumbre'
      ? [
          'Mi papá murió hace quince años,',
          'nunca hicimos papeles de sucesión',
          'y el vecino corrió el muro dos metros',
          'sobre el solar de nuestra casa.',
        ]
      : [
          'Buenos días, tengo setenta y cuatro años,',
          'mi médico me ordenó las pastillas de la tensión',
          'y en el dispensario de la EPS dicen que',
          'están agotadas desde hace dos semanas.',
        ];

  const notify = (msg) => {
    setToast(msg);
    setTimeout(() => setToast(''), 3800);
  };

  const switchCase = (nextKey) => {
    const safeKey = LEGAL_CASES[nextKey] ? nextKey : 'medicamentos';
    setCaseKey(safeKey);
    setSelectedOptionId(LEGAL_CASES[safeKey].options[0].id);
    setFacts(LEGAL_CASES[safeKey].facts);
    setChecklist(LEGAL_CASES[safeKey].checklist);
    setTranscriptIndex(0);
  };

  // Avance progresivo de transcripción cuando el micrófono está grabando
  useEffect(() => {
    if (!isListening) return;
    setTranscriptIndex(1);
    const timer = setInterval(() => {
      setTranscriptIndex((prev) => (prev < 4 ? prev + 1 : prev));
    }, 1050);
    return () => clearInterval(timer);
  }, [isListening]);

  // Lectura real por voz en español (Web Speech API)
  const handleSpeak = useCallback(
    (overrideText) => {
      if (typeof window === 'undefined' || !('speechSynthesis' in window)) {
        notify('Voz activa: ' + (overrideText || activeCase.voiceSummary));
        return;
      }
      if (isSpeaking) {
        window.speechSynthesis.cancel();
        setIsSpeaking(false);
        return;
      }
      window.speechSynthesis.cancel();
      const text =
        overrideText ||
        (viewMode === 'web' && webScreen === 'W1'
          ? 'EntiApp. ¿A qué puerta toco? Reciba orientación clara, gratuita y verificada sobre a qué entidad pública acudir en Colombia. Presione Hablar ahora o la barra espaciadora.'
          : viewMode === 'web' && webScreen === 'W2'
          ? `Paso dos de cuatro. ${activeCase.question}`
          : activeCase.voiceSummary);

      const utter = new SpeechSynthesisUtterance(text);
      utter.lang = 'es-CO';
      utter.rate = voiceRate;
      utter.onend = () => setIsSpeaking(false);
      utter.onerror = () => setIsSpeaking(false);
      setIsSpeaking(true);
      window.speechSynthesis.speak(utter);
    },
    [isSpeaking, activeCase, viewMode, webScreen, voiceRate]
  );

  // Atajo de barra espaciadora para adultos mayores / accesibilidad
  useEffect(() => {
    const onKey = (e) => {
      const tag = document.activeElement?.tagName?.toLowerCase();
      if (tag === 'input' || tag === 'textarea' || tag === 'select' || tag === 'button') return;
      if (e.code === 'Space') {
        if (viewMode === 'web' && (webScreen === 'W1' || webScreen === 'W2')) {
          e.preventDefault();
          if (webScreen === 'W1') {
            setWebScreen('W2');
            setIsListening(true);
          } else {
            setIsListening((v) => !v);
          }
        } else if (viewMode === 'mobile' && (mobileScreen === 'M1' || mobileScreen === 'M2')) {
          e.preventDefault();
          if (mobileScreen === 'M1') {
            setMobileScreen('M2');
            setIsListening(true);
          } else {
            setIsListening(false);
            setMobileScreen('M3');
          }
        }
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [viewMode, webScreen, mobileScreen]);

  const toggleCheck = (id) => {
    setChecklist((prev) => prev.map((c) => (c.id === id ? { ...c, checked: !c.checked } : c)));
  };

  // Tokens dinámicos Mastra Dark vs Alto Contraste AAA
  const ui = highContrast
    ? {
        canvas: '#000000',
        card: '#050505',
        cardElevated: '#0A0A0A',
        border: '2px solid #FFFFFF',
        borderSubtle: '1px solid #FFFFFF',
        text: '#FFFFFF',
        muted: '#E4E4E7',
        neon: '#4ADE80',
        amber: '#FBBF24',
        silverBtnBg: '#FFFFFF',
        silverBtnText: '#000000',
        crimsonBg: '#450A0A',
        crimsonBorder: '2px solid #F87171',
        crimsonText: '#FCA5A5',
      }
    : {
        canvas: '#080809',
        card: '#111114',
        cardElevated: '#16161A',
        border: '1px solid rgba(255, 255, 255, 0.09)',
        borderSubtle: '1px solid rgba(255, 255, 255, 0.06)',
        text: '#FFFFFF',
        muted: '#9CA3AF',
        neon: '#22C55E',
        amber: '#F3A853',
        silverBtnBg: '#E4E4E7',
        silverBtnText: '#09090B',
        crimsonBg: 'rgba(127, 29, 29, 0.36)',
        crimsonBorder: '1px solid rgba(248, 113, 113, 0.28)',
        crimsonText: '#F87171',
      };

  // ==========================================================================
  // NAVBAR SUPERIOR ESTILO MASTRA + PESTAÑA COLGANTE ÁMBAR (#F3A853)
  // ==========================================================================
  const renderMastraNavbar = () => {
    const isEmergencyScreen = viewMode === 'web' && webScreen === 'W5';
    return (
      <header className="w-full sticky top-0 z-40" style={{ backgroundColor: ui.canvas }}>
        {/* Barra principal oscura con borde inferior hairline white/8 */}
        <div style={{ borderBottom: ui.border }}>
          <div className="max-w-[1280px] mx-auto px-4 sm:px-8 h-16 sm:h-[68px] flex items-center justify-between gap-3">
            {/* Izquierda: Monograma geométrico tipo Mastra + wordmark entiapp + nav con bullets */}
            <div className="flex items-center gap-7">
              <button
                type="button"
                onClick={() => {
                  setIsListening(false);
                  if (viewMode === 'mobile') setMobileScreen('M1');
                  else {
                    setViewMode('web');
                    setWebScreen('W1');
                  }
                }}
                className="mastra-focus flex items-center gap-2.5 text-left group"
                aria-label="entiapp — Ir al inicio"
              >
                {/* Monograma geométrico inspirado en Mastra + arco de puerta */}
                <span className="w-7 h-7 rounded-lg bg-white text-[#080809] flex items-center justify-center font-black text-sm tracking-tighter">
                  eA
                </span>
                <span className="text-white font-bold text-xl tracking-[-0.03em]">
                  entiapp
                </span>
              </button>

              {!isEmergencyScreen && (
                <nav aria-label="Navegación principal" className="hidden lg:flex items-center gap-6 text-sm">
                  {[
                    { id: 'W1', label: 'Orientador', dot: true },
                    { id: 'W6', label: 'Cómo funciona', dot: true },
                    { id: 'W7', label: 'Observatorio', dot: true },
                    { id: 'W4', label: 'Modo Offline', dot: false },
                    { id: 'W8', label: 'Accesibilidad', dot: false },
                  ].map((item) => {
                    const active = viewMode === 'web' && webScreen === item.id;
                    return (
                      <button
                        key={item.id}
                        type="button"
                        onClick={() => {
                          setViewMode('web');
                          setWebScreen(item.id);
                        }}
                        className={`mastra-focus flex items-center gap-2 transition-colors py-1 ${
                          active ? 'text-white font-semibold' : 'text-[#9CA3AF] hover:text-white'
                        }`}
                      >
                        {item.dot && (
                          <span
                            className="w-1.5 h-1.5 rounded-full"
                            style={{ backgroundColor: active ? ui.neon : '#52525B' }}
                          />
                        )}
                        <span>{item.label}</span>
                      </button>
                    );
                  })}
                </nav>
              )}
            </div>

            {/* Derecha: Controles de accesibilidad tercera edad + Switcher de Vista en píldora */}
            <div className="flex items-center gap-2">
              <div className="flex items-center gap-1" role="group" aria-label="Tamaño de letra y contraste">
                <button
                  type="button"
                  onClick={() => setFontStep((s) => Math.max(0, s - 1))}
                  disabled={fontStep === 0}
                  aria-label="Reducir tamaño de texto"
                  style={{ border: ui.border, backgroundColor: ui.card }}
                  className="mastra-focus px-2.5 h-9 rounded-full text-xs font-bold text-white disabled:opacity-35 hover:bg-[#1C1C20]"
                >
                  A−
                </button>
                <button
                  type="button"
                  onClick={() => setFontStep((s) => Math.min(3, s + 1))}
                  disabled={fontStep === 3}
                  aria-label="Aumentar tamaño de texto"
                  style={{ border: ui.border, backgroundColor: ui.card }}
                  className="mastra-focus px-2.5 h-9 rounded-full text-xs font-bold text-white disabled:opacity-35 hover:bg-[#1C1C20]"
                >
                  A+
                </button>
                <button
                  type="button"
                  onClick={() => setHighContrast((v) => !v)}
                  aria-pressed={highContrast}
                  style={{
                    border: highContrast ? '2px solid #4ADE80' : ui.border,
                    backgroundColor: highContrast ? '#FFFFFF' : ui.card,
                    color: highContrast ? '#000000' : '#D4D4D8',
                  }}
                  className="mastra-focus hidden sm:inline-flex items-center gap-1.5 px-3 h-9 rounded-full text-xs font-semibold"
                >
                  <Eye className="w-3.5 h-3.5" />
                  <span>Contraste</span>
                </button>
              </div>

              {/* Botón píldora Escuchar (TTS Español) estilo "Sign Up" de Mastra */}
              <button
                type="button"
                onClick={() => handleSpeak()}
                aria-pressed={isSpeaking}
                style={{
                  backgroundColor: isSpeaking ? ui.neon : '#141417',
                  color: isSpeaking ? '#052E16' : '#FFFFFF',
                  border: isSpeaking ? 'none' : '1px solid rgba(255,255,255,0.18)',
                }}
                className="mastra-focus inline-flex items-center gap-1.5 px-4 h-9 rounded-full text-xs sm:text-sm font-semibold transition-transform active:scale-95"
              >
                {isSpeaking ? <Square className="w-3.5 h-3.5 fill-current" /> : <Volume2 className="w-3.5 h-3.5" />}
                <span>{isSpeaking ? 'Detener' : 'Escuchar'}</span>
              </button>
            </div>
          </div>
        </div>

        {/* Sub-barra: Pestaña colgante naranja/ámbar IDÉNTICA a Mastra + Selector Web / Móvil / Design System */}
        <div className="max-w-[1280px] mx-auto px-4 sm:px-8 flex flex-wrap items-start justify-between gap-3">
          {/* Hanging Amber Pill Tab (#F3A853) con orejas curvas superiores */}
          <div className="relative flex items-start">
            {/* Curva cóncava izquierda */}
            <svg width="16" height="16" viewBox="0 0 16 16" className="hidden sm:block shrink-0" aria-hidden="true">
              <path d="M0 0 H16 V16 C16 7.163 8.837 0 0 0 Z" fill={ui.amber} />
            </svg>
            <button
              type="button"
              onClick={() => {
                setViewMode('web');
                setWebScreen('W3');
              }}
              style={{ backgroundColor: ui.amber, color: '#0A0A0B' }}
              className="mastra-focus px-4 sm:px-6 py-2 rounded-b-2xl sm:rounded-t-none text-xs sm:text-sm font-semibold inline-flex items-center gap-2 shadow-lg"
            >
              <span className="font-bold">LegalApp + ChromaDB</span>
              <span className="opacity-60">•</span>
              <span>Orientación ciudadana verificada sin alucinaciones</span>
              <ArrowRight className="w-3.5 h-3.5 shrink-0" />
            </button>
            {/* Curva cóncava derecha */}
            <svg width="16" height="16" viewBox="0 0 16 16" className="hidden sm:block shrink-0" aria-hidden="true">
              <path d="M16 0 H0 V16 C0 7.163 7.163 0 16 0 Z" fill={ui.amber} />
            </svg>
          </div>

          {/* Conmutador compacto de entorno y pantallas para demo / hackathon */}
          <div className="py-2 flex flex-wrap items-center gap-1.5">
            {[
              { id: 'web', label: 'Web (W1–W8)' },
              { id: 'mobile', label: 'Móvil 390×844 (M1–M7)' },
              { id: 'system', label: 'Design System & RAG' },
            ].map((m) => {
              const active = viewMode === m.id;
              return (
                <button
                  key={m.id}
                  type="button"
                  onClick={() => setViewMode(m.id)}
                  style={{
                    backgroundColor: active ? '#E4E4E7' : '#121215',
                    color: active ? '#09090B' : '#A1A1AA',
                    border: active ? 'none' : ui.border,
                  }}
                  className="mastra-focus px-3 py-1 rounded-full text-xs font-bold transition-colors"
                >
                  {m.label}
                </button>
              );
            })}
          </div>
        </div>

        {/* Tira de salto rápido W1..W8 cuando está en modo Web */}
        {viewMode === 'web' && (
          <div className="max-w-[1280px] mx-auto px-4 sm:px-8 pt-2 pb-1 flex flex-wrap items-center gap-1.5">
            {[
              { id: 'W1', name: 'W1 Inicio' },
              { id: 'W2', name: 'W2 Conversación' },
              { id: 'W3', name: 'W3 Su Ruta' },
              { id: 'W4', name: 'W4 Offline' },
              { id: 'W5', name: 'W5 Emergencia' },
              { id: 'W6', name: 'W6 Confianza' },
              { id: 'W7', name: 'W7 Observatorio' },
              { id: 'W8', name: 'W8 Ajustes' },
            ].map((s) => {
              const isCurrent = webScreen === s.id;
              return (
                <button
                  key={s.id}
                  type="button"
                  onClick={() => {
                    setIsListening(false);
                    setWebScreen(s.id);
                  }}
                  style={{
                    backgroundColor: isCurrent ? 'rgba(255,255,255,0.12)' : 'transparent',
                    color: isCurrent ? '#FFFFFF' : '#71717A',
                    border: isCurrent ? '1px solid rgba(255,255,255,0.2)' : '1px solid transparent',
                  }}
                  className="mastra-focus px-2.5 py-1 rounded-full text-xs font-medium hover:text-white"
                >
                  {s.name}
                </button>
              );
            })}
          </div>
        )}
      </header>
    );
  };

  // ==========================================================================
  // PANTALLA W1: HERO MASTRA SPLIT + TARJETA FLOTANTE "EVALS/RUTAS" + TABLA
  // ==========================================================================
  const renderW1 = () => (
    <div className="max-w-[1280px] mx-auto px-4 sm:px-8 pt-8 sm:pt-14 pb-20">
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-8 items-center">
        {/* COLUMNA IZQUIERDA (Cols 1-5): Titular blanco puro, subtítulo con verde neón, 2 píldoras */}
        <div className="lg:col-span-5">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-semibold mb-5" style={{ backgroundColor: ui.card, border: ui.border, color: '#D4D4D8' }}>
            <span className="w-2 h-2 rounded-full" style={{ backgroundColor: ui.neon }} />
            <span>¿A qué puerta toco? • Colombia</span>
          </div>

          <h1
            className="font-bold tracking-[-0.035em] text-white"
            style={{ fontSize: 'clamp(2.6rem, 4.7vw, 4.25rem)', lineHeight: 1.05 }}
          >
            Cuéntenos qué le pasó.
          </h1>

          <p className="mt-6 text-lg sm:text-xl leading-relaxed" style={{ color: ui.muted }}>
            Reciba orientación clara, gratuita y{' '}
            <span style={{ color: ui.neon }} className="font-semibold">
              verificada
            </span>{' '}
            por voz o texto sobre a qué autoridad pública acudir, qué ley la respalda y qué papeles llevar.
          </p>

          {/* Dos botones píldora idénticos a "Get a demo" y "Quickstart ↗" de Mastra */}
          <div className="mt-9 flex flex-wrap items-center gap-3.5">
            <button
              type="button"
              onClick={() => {
                setIsListening(true);
                setWebScreen('W2');
              }}
              style={{
                backgroundColor: ui.silverBtnBg,
                color: ui.silverBtnText,
              }}
              className="mastra-focus min-h-[54px] px-7 rounded-full font-semibold text-base sm:text-lg inline-flex items-center gap-2.5 hover:bg-white transition-all"
            >
              <Mic className="w-5 h-5" />
              <span>Hablar ahora</span>
            </button>

            <button
              type="button"
              onClick={() => {
                setIsListening(false);
                setWebScreen('W2');
              }}
              style={{
                backgroundColor: '#131316',
                color: '#FFFFFF',
                border: '1px solid rgba(255,255,255,0.16)',
              }}
              className="mastra-focus min-h-[54px] px-7 rounded-full font-semibold text-base sm:text-lg inline-flex items-center gap-2 hover:border-white/35 transition-all"
            >
              <span>Escribir mi caso</span>
              <ArrowUpRight className="w-4 h-4 text-[#A1A1AA]" />
            </button>
          </div>

          <p className="mt-4 text-xs sm:text-sm flex items-center gap-2" style={{ color: '#71717A' }}>
            <Keyboard className="w-4 h-4 shrink-0" />
            <span>Presione la <strong className="text-[#D4D4D8]">barra espaciadora</strong> para activar el micrófono al instante.</span>
          </p>
        </div>

        {/* COLUMNA DERECHA (Cols 6-12): Composición multicapa idéntica a la imagen Mastra */}
        <div className="lg:col-span-7 relative pt-4 lg:pt-6">
          {/* Tarjeta flotante superpuesta izquierda (Equivalente exacto a la tarjeta "Evals" de Mastra) */}
          <div
            style={{
              backgroundColor: '#141417',
              border: '1px solid rgba(255,255,255,0.12)',
              boxShadow: '0 28px 60px rgba(0, 0, 0, 0.85)',
            }}
            className="lg:absolute lg:-left-2 lg:-top-2 z-20 w-full sm:w-[275px] rounded-[24px] p-5 mb-5 lg:mb-0"
          >
            <p className="text-sm font-medium mb-4" style={{ color: '#8E8E93' }}>
              Motor Jurídico RAG
            </p>
            <div className="space-y-1.5">
              {[
                { id: 'experimentos', icon: FlaskConical, label: 'Rutas LegalApp' },
                { id: 'certeza', icon: Percent, label: 'Umbral de Certeza' },
                { id: 'chromadb', icon: Database, label: 'Normas ChromaDB' },
              ].map((tab) => {
                const IconComp = tab.icon;
                const active = activeLayerTab === tab.id;
                return (
                  <button
                    key={tab.id}
                    type="button"
                    onClick={() => setActiveLayerTab(tab.id)}
                    className={`mastra-focus w-full flex items-center gap-3 px-3 py-2.5 rounded-xl text-left transition-colors ${
                      active ? 'bg-white/[0.07] text-white font-semibold' : 'text-[#A1A1AA] hover:text-white'
                    }`}
                  >
                    <IconComp className="w-4 h-4 shrink-0" />
                    <span className="text-base">{tab.label}</span>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Tabla oscura derecha con cabecera Annotation / Score y fila carmesí #2 (Idéntica a Mastra) */}
          <div
            style={{
              backgroundColor: '#0D0D10',
              border: ui.border,
            }}
            className="rounded-[24px] p-5 sm:p-6 lg:pl-[255px]"
          >
            {/* Cabecera con métricas de colores (100% AVG, 78%, 98.2%, 62%) */}
            <div className="grid grid-cols-12 pb-4 mb-3 text-xs" style={{ borderBottom: ui.borderSubtle }}>
              <div className="col-span-8 pr-3 flex flex-col justify-between" style={{ borderRight: ui.borderSubtle }}>
                <span style={{ color: '#8E8E93' }}>Autoridad y Norma Verificada</span>
                <span className="text-[11px] mt-3" style={{ color: '#71717A' }}>
                  Toque cualquier caso real para inspeccionar su ruta completa
                </span>
              </div>
              <div className="col-span-4 pl-4">
                <span style={{ color: '#8E8E93' }} className="block mb-1.5">Certeza</span>
                <div className="space-y-0.5 font-mono text-xs">
                  <div><span className="text-white font-bold">100%</span> <span className="text-[#71717A] text-[10px]">EPS</span></div>
                  <div><span className="text-[#C084FC] font-semibold">78%</span> <span className="text-[#71717A] text-[10px]">UMBRAL</span></div>
                  <div><span className="text-[#38BDF8] font-semibold">98.2%</span></div>
                  <div><span className="text-[#FBBF24] font-semibold">62%</span> <span className="text-[#71717A] text-[10px]">REMITE</span></div>
                </div>
              </div>
            </div>

            {/* Filas numeradas 1..5 con la fila #2 en píldora carmesí oscuro exacto */}
            <div className="space-y-1.5 text-sm">
              {[
                {
                  idx: 1,
                  type: 'ok',
                  tag: 'ruta',
                  title: 'EPS / Supersalud (Ley 1751 Art. 10)',
                  score: '100%',
                  caseRef: 'medicamentos',
                },
                {
                  idx: 2,
                  type: 'crimson',
                  tag: 'alerta',
                  title: 'Sin certeza documental → Remite a Personería',
                  score: '62%',
                  caseRef: 'incertidumbre',
                },
                {
                  idx: 3,
                  type: 'ok',
                  tag: 'ruta',
                  title: 'Juzgado Familia — Ejecutivo Alimentos (CGP 422)',
                  score: '98.2%',
                  caseRef: 'alimentos',
                },
                {
                  idx: 4,
                  type: 'ok',
                  tag: 'ruta',
                  title: 'Fiscalía URI/SAU — Denuncia Penal (Art. 233)',
                  score: '100%',
                  caseRef: 'alimentos',
                },
                {
                  idx: 5,
                  type: 'ok',
                  tag: 'paso',
                  title: 'Comisaría de Familia — Conciliación previa',
                  score: '100%',
                  caseRef: 'alimentos',
                },
              ].map((row) => {
                const isAlert = row.type === 'crimson';
                return (
                  <button
                    key={row.idx}
                    type="button"
                    onClick={() => {
                      switchCase(row.caseRef);
                      setWebScreen('W3');
                    }}
                    style={
                      isAlert
                        ? {
                            backgroundColor: ui.crimsonBg,
                            border: ui.crimsonBorder,
                          }
                        : {
                            backgroundColor: 'transparent',
                            border: '1px solid transparent',
                          }
                    }
                    className="mastra-focus w-full px-3.5 py-2.5 rounded-xl flex items-center justify-between gap-2 text-left hover:bg-white/[0.04] transition-colors"
                  >
                    <div className="flex items-center gap-3 min-w-0">
                      <span className="text-xs font-mono w-3" style={{ color: isAlert ? ui.crimsonText : '#71717A' }}>
                        {row.idx}
                      </span>
                      {isAlert ? (
                        <AlertCircle className="w-4 h-4 shrink-0" style={{ color: ui.crimsonText }} />
                      ) : (
                        <CircleDot className="w-4 h-4 shrink-0 text-[#52525B]" />
                      )}
                      <span className="text-xs hidden sm:inline" style={{ color: isAlert ? '#FCA5A5' : '#71717A' }}>
                        {row.tag}
                      </span>
                      <span className="truncate font-medium" style={{ color: isAlert ? '#FECACA' : '#E4E4E7' }}>
                        {row.title}
                      </span>
                    </div>
                    <span
                      className="font-mono font-bold text-xs sm:text-sm shrink-0"
                      style={{ color: isAlert ? ui.crimsonText : '#FFFFFF' }}
                    >
                      {row.score}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>
        </div>
      </div>

      {/* SECCIÓN INFERIOR: "O elija su situación frecuente" */}
      <section className="mt-20 pt-12" style={{ borderTop: ui.border }}>
        <div className="flex flex-wrap items-end justify-between gap-4 mb-7">
          <div>
            <h2 className="text-2xl sm:text-3xl font-bold tracking-[-0.02em] text-white">
              O elija su situación frecuente
            </h2>
            <p className="text-base mt-1" style={{ color: ui.muted }}>
              Seleccione un problema cotidiano para abrir las puertas públicas competentes.
            </p>
          </div>
          <button
            type="button"
            onClick={() => setWebScreen('W4')}
            style={{ border: ui.border, backgroundColor: ui.card }}
            className="mastra-focus px-4 py-2 rounded-full text-xs sm:text-sm font-semibold text-[#D4D4D8] inline-flex items-center gap-2 hover:text-white"
          >
            <WifiOff className="w-4 h-4 text-[#F3A853]" />
            <span>¿Sin señal? Abrir asistente guiado offline</span>
          </button>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {QUICK_SITUATIONS.map((sit) => {
            const IconComp = sit.icon;
            const crimson = sit.isCrimson || sit.isEmergency;
            return (
              <button
                key={sit.id}
                type="button"
                onClick={() => {
                  if (sit.isEmergency) {
                    setWebScreen('W5');
                  } else {
                    switchCase(sit.caseKey);
                    setIsListening(false);
                    setWebScreen('W2');
                  }
                }}
                style={{
                  backgroundColor: crimson ? ui.crimsonBg : ui.card,
                  border: crimson ? ui.crimsonBorder : ui.border,
                }}
                className="mastra-focus min-h-[68px] px-5 py-4 rounded-2xl flex items-center justify-between gap-4 text-left hover:border-white/25 transition-all group"
              >
                <div className="flex items-center gap-4">
                  <div
                    className="w-10 h-10 rounded-xl flex items-center justify-center shrink-0"
                    style={{
                      backgroundColor: crimson ? 'rgba(248,113,113,0.15)' : 'rgba(255,255,255,0.05)',
                      color: crimson ? ui.crimsonText : '#FFFFFF',
                    }}
                  >
                    <IconComp className="w-5 h-5" />
                  </div>
                  <span className="font-semibold text-base sm:text-lg text-white">
                    {sit.label}
                  </span>
                </div>
                <div className="flex items-center gap-3 shrink-0">
                  <span
                    className="text-xs font-mono px-2.5 py-1 rounded-full hidden sm:inline-block"
                    style={{
                      backgroundColor: crimson ? 'rgba(0,0,0,0.35)' : 'rgba(255,255,255,0.05)',
                      color: crimson ? ui.crimsonText : '#A1A1AA',
                    }}
                  >
                    {sit.tag}
                  </span>
                  <ArrowUpRight className="w-4 h-4 text-[#71717A] group-hover:text-white transition-colors" />
                </div>
              </button>
            );
          })}
        </div>
      </section>

      {/* CÓMO FUNCIONA 01 / 02 / 03 MINIMAL DARK */}
      <section className="mt-16 pt-12 grid grid-cols-1 md:grid-cols-3 gap-6" style={{ borderTop: ui.border }}>
        {[
          {
            num: '01',
            title: 'Relate sin jerga legal',
            desc: 'Hable despacio o escriba como se lo contaría a un vecino. No guardamos su voz.',
          },
          {
            num: '02',
            title: 'Orientamos sin asesorar',
            desc: 'Si existen dos caminos legales (como Juzgado o Fiscalía), le explicamos ambos con su ley.',
          },
          {
            num: '03',
            title: 'Abstención responsable',
            desc: 'Cuando un caso no tiene certeza suficiente (<78%), remitimos a un abogado gratuito en Personería.',
          },
        ].map((st) => (
          <div
            key={st.num}
            style={{ backgroundColor: ui.card, border: ui.border }}
            className="rounded-[22px] p-6"
          >
            <span className="font-mono text-sm font-bold px-2.5 py-1 rounded-full bg-white/5 text-[#22C55E]">
              {st.num}
            </span>
            <h3 className="text-xl font-bold text-white mt-4">{st.title}</h3>
            <p className="mt-2 text-base leading-relaxed" style={{ color: ui.muted }}>
              {st.desc}
            </p>
          </div>
        ))}
      </section>
    </div>
  );

  // ==========================================================================
  // PANTALLA W2: CONVERSACIÓN SPLIT VIEW (PREGUNTA + TARJETA "LO QUE ENTENDIMOS")
  // ==========================================================================
  const renderW2 = () => (
    <div className="max-w-[1280px] mx-auto px-4 sm:px-8 pt-8 pb-20">
      {/* Selector de los 3 casos de prueba en vivo */}
      <div className="pb-5 mb-8 flex flex-wrap items-center justify-between gap-3" style={{ borderBottom: ui.border }}>
        <button
          type="button"
          onClick={() => {
            setIsListening(false);
            setWebScreen('W1');
          }}
          className="mastra-focus inline-flex items-center gap-2 text-sm font-semibold text-[#D4D4D8] hover:text-white"
        >
          <ArrowLeft className="w-4 h-4" />
          <span>Volver al inicio</span>
        </button>

        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs text-[#71717A] mr-1">Probar escenario jurídico:</span>
          {[
            { key: 'medicamentos', label: '1. Salud / EPS (100%)' },
            { key: 'alimentos', label: '2. Alimentos • 2 Autoridades (98.2%)' },
            { key: 'incertidumbre', label: '3. Baja Certeza • Remisión (62%)' },
          ].map((c) => (
            <button
              key={c.key}
              type="button"
              onClick={() => switchCase(c.key)}
              style={{
                backgroundColor: caseKey === c.key ? '#E4E4E7' : ui.card,
                color: caseKey === c.key ? '#09090B' : '#D4D4D8',
                border: ui.border,
              }}
              className="mastra-focus px-3.5 py-1.5 rounded-full text-xs font-bold"
            >
              {c.label}
            </button>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 items-start">
        {/* IZQUIERDA (Cols 1-7): Pregunta aclaratoria + Opciones + Transcripción de voz */}
        <div className="lg:col-span-7">
          <div className="mb-6">
            <div className="flex items-center justify-between text-sm font-semibold mb-2.5">
              <span style={{ color: ui.amber }}>Paso 2 de 4 • Pregunta aclaratoria</span>
              <button
                type="button"
                onClick={() => handleSpeak(activeCase.question)}
                className="mastra-focus inline-flex items-center gap-1.5 text-xs font-bold px-3 py-1.5 rounded-full bg-white/5 text-white hover:bg-white/10"
              >
                <Volume2 className="w-3.5 h-3.5 text-[#22C55E]" />
                <span>Escuchar pregunta</span>
              </button>
            </div>
            <div className="w-full h-1.5 rounded-full bg-white/10 overflow-hidden">
              <div className="h-full rounded-full" style={{ width: '50%', backgroundColor: ui.neon }} />
            </div>
          </div>

          <h1
            className="font-bold tracking-[-0.03em] text-white mb-7"
            style={{ fontSize: 'clamp(1.85rem, 3.2vw, 2.75rem)', lineHeight: 1.12 }}
          >
            {activeCase.question}
          </h1>

          {/* Opciones grandes apiladas */}
          <div className="space-y-3" role="radiogroup" aria-label={activeCase.question}>
            {activeCase.options.map((opt) => {
              const selected = selectedOptionId === opt.id;
              return (
                <button
                  key={opt.id}
                  type="button"
                  role="radio"
                  aria-checked={selected}
                  onClick={() => {
                    setSelectedOptionId(opt.id);
                    setWebScreen('W3');
                  }}
                  style={{
                    backgroundColor: selected ? '#1A1A20' : ui.card,
                    border: selected ? `1.5px solid ${ui.neon}` : ui.border,
                  }}
                  className="mastra-focus w-full min-h-[68px] px-5 py-4 rounded-2xl flex items-center justify-between gap-4 text-left hover:border-white/30 transition-all"
                >
                  <div>
                    <span className="font-bold text-base sm:text-lg text-white block">{opt.label}</span>
                    <span className="text-xs sm:text-sm mt-0.5 block" style={{ color: ui.muted }}>
                      {opt.sub}
                    </span>
                  </div>
                  <span className="w-9 h-9 rounded-full bg-white/5 flex items-center justify-center shrink-0 text-white">
                    <ArrowRight className="w-4 h-4" />
                  </span>
                </button>
              );
            })}
          </div>

          {/* Entrada de voz en vivo con forma de onda verde neón y subrayado ámbar */}
          <div
            style={{ backgroundColor: ui.card, border: ui.border }}
            className="mt-7 rounded-[22px] p-5"
          >
            <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
              <button
                type="button"
                onClick={() => setIsListening((v) => !v)}
                style={{
                  backgroundColor: isListening ? ui.neon : ui.silverBtnBg,
                  color: '#09090B',
                }}
                className="mastra-focus min-h-[50px] px-6 rounded-full font-bold text-sm sm:text-base inline-flex items-center gap-2.5"
              >
                {isListening ? <Square className="w-4 h-4 fill-current" /> : <Mic className="w-4 h-4" />}
                <span>{isListening ? 'Detener micrófono' : 'Responder hablando'}</span>
              </button>

              {transcriptIndex > 0 && (
                <button
                  type="button"
                  onClick={() => {
                    setIsListening(false);
                    setWebScreen('W3');
                  }}
                  style={{ border: '1px solid rgba(255,255,255,0.2)' }}
                  className="mastra-focus min-h-[50px] px-5 rounded-full text-sm font-semibold text-white inline-flex items-center gap-2"
                >
                  <span>Ver mi ruta con este relato</span>
                  <ArrowUpRight className="w-4 h-4" />
                </button>
              )}
            </div>

            <div
              aria-live="polite"
              className="rounded-xl p-4"
              style={{ backgroundColor: '#0A0A0C', border: ui.borderSubtle }}
            >
              <div className="flex items-center gap-2 text-xs font-semibold mb-2" style={{ color: isListening ? ui.neon : '#71717A' }}>
                <span className={`w-2 h-2 rounded-full ${isListening ? 'animate-ping' : ''}`} style={{ backgroundColor: isListening ? ui.neon : '#52525B' }} />
                <span>{isListening ? 'Escuchando con calma (no cortamos sus pausas)...' : 'Transcripción de voz'}</span>
              </div>
              <p className="text-base sm:text-lg leading-relaxed text-[#E4E4E7]">
                {transcriptIndex === 0 ? (
                  <span style={{ color: '#71717A' }}>
                    Toque &ldquo;Responder hablando&rdquo; o la barra espaciadora para dictar su respuesta.
                  </span>
                ) : (
                  livePhrases.slice(0, transcriptIndex).map((phrase, idx, arr) => (
                    <span
                      key={idx}
                      style={
                        idx === arr.length - 1
                          ? {
                              textDecoration: 'underline',
                              textDecorationColor: ui.amber,
                              textDecorationThickness: '3px',
                              textUnderlineOffset: '5px',
                              color: '#FFFFFF',
                              fontWeight: 600,
                            }
                          : undefined
                      }
                    >
                      {phrase}{' '}
                    </span>
                  ))
                )}
              </p>
            </div>
          </div>

          {/* Campo opcional por teclado */}
          <div className="mt-6 flex flex-col sm:flex-row gap-3">
            <input
              type="text"
              value={customInput}
              onChange={(e) => setCustomInput(e.target.value)}
              placeholder="O escriba otra respuesta con sus palabras..."
              aria-label="Escribir otra respuesta"
              style={{ backgroundColor: ui.card, border: ui.border }}
              className="mastra-focus flex-1 min-h-[52px] px-5 rounded-full text-white placeholder-[#71717A] text-base"
            />
            <button
              type="button"
              onClick={() => {
                if (customInput.trim()) {
                  setFacts((prev) => [...prev, customInput.trim()]);
                  setCustomInput('');
                }
                setWebScreen('W3');
              }}
              style={{ backgroundColor: '#18181C', border: '1px solid rgba(255,255,255,0.18)' }}
              className="mastra-focus min-h-[52px] px-6 rounded-full font-semibold text-white inline-flex items-center justify-center gap-2"
            >
              <span>Continuar</span>
              <ArrowUpRight className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* DERECHA (Cols 8-12): Tarjeta flotante Mastra "Lo que entendimos" */}
        <aside className="lg:col-span-5">
          <div
            style={{
              backgroundColor: ui.cardElevated,
              border: '1px solid rgba(255,255,255,0.12)',
              boxShadow: '0 24px 48px rgba(0,0,0,0.65)',
            }}
            className="rounded-[24px] p-6"
          >
            <div className="flex items-center justify-between gap-2 pb-4 mb-4" style={{ borderBottom: ui.borderSubtle }}>
              <div>
                <span className="text-xs uppercase tracking-wider font-semibold" style={{ color: '#8E8E93' }}>
                  Contexto extraído
                </span>
                <h2 className="text-xl font-bold text-white mt-0.5">Lo que entendimos</h2>
              </div>
              <span
                className="font-mono text-xs font-bold px-3 py-1 rounded-full"
                style={{
                  backgroundColor: activeCase.isLowCertainty ? ui.crimsonBg : 'rgba(34,197,94,0.14)',
                  color: activeCase.isLowCertainty ? ui.crimsonText : ui.neon,
                  border: activeCase.isLowCertainty ? ui.crimsonBorder : '1px solid rgba(34,197,94,0.3)',
                }}
              >
                Certeza {activeCase.certainty}%
              </span>
            </div>

            <ul className="space-y-3">
              {facts.map((f, idx) => (
                <li
                  key={idx}
                  style={{ backgroundColor: '#0F0F12', border: ui.borderSubtle }}
                  className="p-3.5 rounded-xl flex items-start justify-between gap-3"
                >
                  {editingFactIndex === idx ? (
                    <div className="w-full space-y-2">
                      <input
                        type="text"
                        value={f}
                        onChange={(e) => {
                          const copy = [...facts];
                          copy[idx] = e.target.value;
                          setFacts(copy);
                        }}
                        className="w-full px-3 py-2 rounded-lg bg-black text-white border border-white/25 text-sm"
                      />
                      <button
                        type="button"
                        onClick={() => setEditingFactIndex(null)}
                        className="px-3 py-1 rounded-full bg-[#E4E4E7] text-black text-xs font-bold"
                      >
                        Guardar
                      </button>
                    </div>
                  ) : (
                    <>
                      <span className="text-sm sm:text-base text-[#E4E4E7] leading-snug">{f}</span>
                      <button
                        type="button"
                        onClick={() => setEditingFactIndex(idx)}
                        className="mastra-focus text-xs font-semibold text-[#A1A1AA] hover:text-white underline shrink-0"
                      >
                        Editar
                      </button>
                    </>
                  )}
                </li>
              ))}
            </ul>

            <div className="mt-6 pt-5 flex items-center justify-between text-xs" style={{ borderTop: ui.borderSubtle, color: '#8E8E93' }}>
              <span>Fuente RAG: LegalApp + ChromaDB</span>
              <button
                type="button"
                onClick={() => setWebScreen('W3')}
                className="mastra-focus font-bold text-white inline-flex items-center gap-1 hover:underline"
              >
                <span>Abrir puerta recomendada</span>
                <ArrowRight className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>
        </aside>
      </div>
    </div>
  );

  // ==========================================================================
  // PANTALLA W3: RESULTADO "SU RUTA" (MULTI-AUTORIDAD, NORMA CITADA Y CHECKLIST)
  // ==========================================================================
  const renderW3 = () => (
    <div className="max-w-[1280px] mx-auto px-4 sm:px-8 pt-8 pb-20">
      {/* Conmutador superior de los 3 casos demostrativos para el jurado */}
      <div className="pb-5 mb-8 flex flex-wrap items-center justify-between gap-3" style={{ borderBottom: ui.border }}>
        <button
          type="button"
          onClick={() => setWebScreen('W2')}
          className="mastra-focus inline-flex items-center gap-2 text-sm font-semibold text-[#D4D4D8] hover:text-white"
        >
          <ArrowLeft className="w-4 h-4" />
          <span>Volver a la pregunta anterior</span>
        </button>

        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs text-[#71717A]">Demostración en vivo:</span>
          {[
            { k: 'medicamentos', label: 'Medicamentos EPS (100%)' },
            { k: 'alimentos', label: 'Alimentos: Juzgado vs. Fiscalía' },
            { k: 'incertidumbre', label: 'Baja Certeza 62% (Remisión)' },
          ].map((btn) => (
            <button
              key={btn.k}
              type="button"
              onClick={() => switchCase(btn.k)}
              style={{
                backgroundColor: caseKey === btn.k ? '#E4E4E7' : ui.card,
                color: caseKey === btn.k ? '#09090B' : '#D4D4D8',
                border: ui.border,
              }}
              className="mastra-focus px-3.5 py-1.5 rounded-full text-xs font-bold"
            >
              {btn.label}
            </button>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 items-start">
        {/* IZQUIERDA (Cols 1-7): Encabezado de Ruta + Alerta Paso Previo + Tarjetas de Autoridades */}
        <div className="lg:col-span-7">
          {/* Cabecera oscura con insignia de certeza */}
          <div
            style={{ backgroundColor: ui.cardElevated, border: ui.border }}
            className="rounded-[26px] p-6 sm:p-8"
          >
            <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
              <span
                className="px-3 py-1 rounded-full text-xs font-bold"
                style={{ backgroundColor: 'rgba(243, 168, 83, 0.16)', color: ui.amber }}
              >
                SU RUTA OFICIAL • {activeCase.badge}
              </span>
              <span
                className="font-mono text-xs sm:text-sm font-bold px-3 py-1 rounded-full"
                style={{
                  backgroundColor: activeCase.isLowCertainty ? ui.crimsonBg : 'rgba(34,197,94,0.14)',
                  color: activeCase.isLowCertainty ? ui.crimsonText : ui.neon,
                  border: activeCase.isLowCertainty ? ui.crimsonBorder : '1px solid rgba(34,197,94,0.3)',
                }}
              >
                Certeza jurídica: {activeCase.certainty}%
              </span>
            </div>

            <h1
              className="font-bold tracking-[-0.03em] text-white"
              style={{ fontSize: 'clamp(1.65rem, 2.7vw, 2.35rem)', lineHeight: 1.18 }}
            >
              {activeCase.routeHeadline}
            </h1>
          </div>

          {/* Fila destacada "Antes de seguir" en estilo Mastra Crimson Pill (#3B181A) */}
          <div
            style={{
              backgroundColor: ui.crimsonBg,
              border: ui.crimsonBorder,
            }}
            className="mt-5 rounded-2xl p-5 flex items-start gap-3.5"
          >
            <AlertCircle className="w-5 h-5 shrink-0 mt-0.5" style={{ color: ui.crimsonText }} />
            <div>
              <h2 className="font-bold text-base sm:text-lg text-[#FECACA]">
                {activeCase.priorStep.title}
              </h2>
              <p className="text-sm sm:text-base mt-1 leading-relaxed text-[#FCA5A5]">
                {activeCase.priorStep.text}
              </p>
            </div>
          </div>

          {/* Lista estructurada de Autoridades Competentes + Norma Citada */}
          <div className="mt-7 space-y-5">
            {activeCase.authorities.map((auth) => (
              <article
                key={auth.num}
                style={{
                  backgroundColor: auth.isAlertRow ? ui.crimsonBg : ui.card,
                  border: auth.isAlertRow ? ui.crimsonBorder : ui.border,
                }}
                className="rounded-[24px] p-6"
              >
                <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
                  <div className="flex items-center gap-3">
                    <span className="font-mono text-sm font-bold px-3 py-1 rounded-full bg-white/10 text-white">
                      Puerta {auth.num}
                    </span>
                    <span className="text-xs font-semibold uppercase tracking-wider text-[#A1A1AA]">
                      Autoridad Competente
                    </span>
                  </div>
                  <span className="font-mono font-bold text-sm" style={{ color: auth.scoreColor }}>
                    {auth.score}
                  </span>
                </div>

                <h3 className="text-xl sm:text-2xl font-bold text-white">
                  {auth.entity}
                </h3>
                <p className="mt-2 text-base sm:text-lg text-[#E4E4E7] leading-relaxed">
                  {auth.purpose}
                </p>

                {/* Bloque de sustento normativo: Explica por qué cita la norma */}
                <div
                  style={{ backgroundColor: '#0A0A0D', border: ui.borderSubtle }}
                  className="mt-4 rounded-xl p-4"
                >
                  <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider mb-1" style={{ color: ui.neon }}>
                    <Scale className="w-3.5 h-3.5" />
                    <span>Fundamento normativo: {auth.norm}</span>
                  </div>
                  <p className="text-sm sm:text-base" style={{ color: ui.muted }}>
                    {auth.whyCompetent}
                  </p>
                </div>

                <div className="mt-4 pt-4 grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm sm:text-base" style={{ borderTop: ui.borderSubtle }}>
                  <div>
                    <span className="font-bold text-white block">Dónde acudir:</span>
                    <span style={{ color: ui.muted }}>{auth.where}</span>
                  </div>
                  <div>
                    <span className="font-bold text-white block">Qué presentar:</span>
                    <span style={{ color: ui.muted }}>{auth.bring}</span>
                  </div>
                </div>
              </article>
            ))}
          </div>

          <p className="mt-6 text-xs sm:text-sm" style={{ color: '#71717A' }}>
            Fuente oficial: {activeCase.source}. Esto es orientación ciudadana, no asesoría legal.
          </p>
        </div>

        {/* DERECHA (Cols 8-12, sticky): Qué llevar + Sede más cercana + Píldoras de acción */}
        <aside className="lg:col-span-5 lg:sticky lg:top-24 space-y-6">
          {/* Píldoras principales de acción */}
          <div className="flex flex-wrap gap-3">
            <button
              type="button"
              onClick={() => handleSpeak(activeCase.voiceSummary)}
              style={{
                backgroundColor: isSpeaking ? ui.neon : ui.silverBtnBg,
                color: '#09090B',
              }}
              className="mastra-focus flex-1 min-h-[54px] px-6 rounded-full font-bold text-base inline-flex items-center justify-center gap-2.5"
            >
              {isSpeaking ? <Square className="w-4 h-4 fill-current" /> : <Volume2 className="w-5 h-5" />}
              <span>{isSpeaking ? 'Detener voz' : 'Escuchar mi ruta'}</span>
            </button>

            <button
              type="button"
              onClick={() => notify('Ruta lista para enviar a su WhatsApp con dirección y documentos.')}
              style={{ backgroundColor: '#141418', border: '1px solid rgba(255,255,255,0.18)' }}
              className="mastra-focus min-h-[54px] px-6 rounded-full font-semibold text-white inline-flex items-center justify-center gap-2"
            >
              <Share2 className="w-4 h-4" />
              <span>WhatsApp</span>
              <ArrowUpRight className="w-4 h-4 text-[#A1A1AA]" />
            </button>
          </div>

          {/* Checklist interactivo "Qué llevar" */}
          <div style={{ backgroundColor: ui.card, border: ui.border }} className="rounded-[24px] p-6">
            <h2 className="text-xl font-bold text-white mb-1">Qué llevar en su carpeta</h2>
            <p className="text-sm mb-4" style={{ color: ui.muted }}>
              Toque cada documento para marcar lo que ya tiene listo:
            </p>
            <div className="space-y-2.5">
              {checklist.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  role="checkbox"
                  aria-checked={item.checked}
                  onClick={() => toggleCheck(item.id)}
                  style={{
                    backgroundColor: item.checked ? 'rgba(34,197,94,0.1)' : '#0B0B0E',
                    border: item.checked ? '1px solid rgba(34,197,94,0.35)' : ui.borderSubtle,
                  }}
                  className="mastra-focus w-full p-3.5 rounded-xl flex items-center gap-3.5 text-left"
                >
                  <span
                    className="w-6 h-6 rounded-md flex items-center justify-center shrink-0"
                    style={{
                      backgroundColor: item.checked ? ui.neon : 'transparent',
                      border: item.checked ? 'none' : '1.5px solid #71717A',
                      color: '#052E16',
                    }}
                  >
                    {item.checked && <Check className="w-4 h-4 stroke-[3]" />}
                  </span>
                  <span className={`text-sm sm:text-base ${item.checked ? 'text-white font-semibold' : 'text-[#D4D4D8]'}`}>
                    {item.label}
                  </span>
                </button>
              ))}
            </div>
          </div>

          {/* Sede más cercana en Bogotá / Colombia */}
          <div style={{ backgroundColor: ui.card, border: ui.border }} className="rounded-[24px] p-6">
            <div className="flex items-center justify-between gap-2 mb-2">
              <h2 className="text-xl font-bold text-white">Sede pública cercana</h2>
              <span className="text-xs font-mono px-2.5 py-0.5 rounded-full bg-white/5 text-[#A1A1AA]">
                {activeCase.office.region}
              </span>
            </div>
            <p className="font-semibold text-base text-white">{activeCase.office.name}</p>
            <p className="text-sm mt-1" style={{ color: ui.muted }}>{activeCase.office.address}</p>
            <p className="text-xs mt-1 mb-4" style={{ color: ui.amber }}>{activeCase.office.hours}</p>

            <div className="mb-4 overflow-hidden rounded-xl" style={{ border: ui.borderSubtle }}>
              <DarkStreetMapSVG highContrast={highContrast} />
            </div>

            <div className="grid grid-cols-3 gap-2">
              <button
                type="button"
                onClick={() => notify('Abriendo indicaciones hacia ' + activeCase.office.address)}
                style={{ backgroundColor: '#18181C', border: ui.border }}
                className="mastra-focus min-h-[46px] px-3 rounded-full text-xs font-bold text-white inline-flex items-center justify-center gap-1.5"
              >
                <MapPin className="w-3.5 h-3.5 text-[#22C55E]" />
                <span>Cómo llegar</span>
              </button>
              <button
                type="button"
                onClick={() => window.print()}
                style={{ backgroundColor: '#18181C', border: ui.border }}
                className="mastra-focus min-h-[46px] px-3 rounded-full text-xs font-bold text-white inline-flex items-center justify-center gap-1.5"
              >
                <Printer className="w-3.5 h-3.5" />
                <span>Imprimir</span>
              </button>
              <button
                type="button"
                onClick={() => notify('Descargando ruta oficial en PDF liviano...')}
                style={{ backgroundColor: '#18181C', border: ui.border }}
                className="mastra-focus min-h-[46px] px-3 rounded-full text-xs font-bold text-white inline-flex items-center justify-center gap-1.5"
              >
                <Download className="w-3.5 h-3.5" />
                <span>PDF</span>
              </button>
            </div>
          </div>
        </aside>
      </div>
    </div>
  );

  // ==========================================================================
  // PANTALLA W4: ASISTENTE GUIADO OFFLINE (PWA SIN INTERNET)
  // ==========================================================================
  const renderW4 = () => (
    <div className="max-w-[1100px] mx-auto px-4 sm:px-8 pt-10 pb-20">
      <div
        style={{ backgroundColor: 'rgba(243, 168, 83, 0.14)', border: '1px solid rgba(243, 168, 83, 0.35)' }}
        className="rounded-full px-5 py-3 mb-8 inline-flex flex-wrap items-center gap-3"
      >
        <WifiOff className="w-4 h-4" style={{ color: ui.amber }} />
        <span className="text-sm font-semibold text-white">
          Modo guiado sin conexión • Funciona offline (PWA con rutas oficiales en caché)
        </span>
      </div>

      <p className="text-sm font-mono mb-2" style={{ color: ui.neon }}>Paso 1 de 4</p>
      <h1 className="text-3xl sm:text-5xl font-bold tracking-[-0.03em] text-white mb-8">
        ¿Qué tipo de problema tiene hoy?
      </h1>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
        {[
          { label: 'Salud y medicamentos', desc: 'EPS, citas, fórmulas pendientes', icon: Pill, key: 'medicamentos' },
          { label: 'Familia y alimentos', desc: 'Cuotas, comisaría, custodia', icon: Users, key: 'alimentos' },
          { label: 'Deudas o dinero', desc: 'Préstamos, salarios, cobros', icon: Wallet, key: 'alimentos' },
          { label: 'Arriendo y vivienda', desc: 'Contratos, servicios, desalojo', icon: Home, key: 'medicamentos' },
          { label: 'Vecinos y convivencia', desc: 'Ruido, mascotas, humedades', icon: VolumeX, key: 'medicamentos' },
          { label: 'Herencias o caso complejo', desc: 'Remisión a abogado gratuito', icon: HelpCircle, key: 'incertidumbre' },
        ].map((cat, idx) => {
          const IconComp = cat.icon;
          return (
            <button
              key={idx}
              type="button"
              onClick={() => {
                switchCase(cat.key);
                setWebScreen('W2');
              }}
              style={{ backgroundColor: ui.card, border: ui.border }}
              className="mastra-focus min-h-[148px] rounded-[24px] p-6 flex flex-col justify-between text-left hover:border-white/30 transition-all group"
            >
              <div className="flex items-center justify-between w-full">
                <div className="w-11 h-11 rounded-2xl bg-white/5 flex items-center justify-center text-white">
                  <IconComp className="w-5 h-5" />
                </div>
                <ArrowUpRight className="w-4 h-4 text-[#71717A] group-hover:text-white" />
              </div>
              <div className="mt-5">
                <span className="font-bold text-lg text-white block">{cat.label}</span>
                <span className="text-sm mt-0.5 block" style={{ color: ui.muted }}>{cat.desc}</span>
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );

  // ==========================================================================
  // PANTALLA W5: ALERTA DE SEGURIDAD (MASTRA CRIMSON ALERT BAR)
  // ==========================================================================
  const renderW5 = () => (
    <div className="max-w-[1140px] mx-auto px-4 sm:px-8 pt-10 pb-20">
      <div
        style={{ backgroundColor: ui.crimsonBg, border: ui.crimsonBorder }}
        className="rounded-2xl px-5 py-3.5 mb-10 flex items-center gap-3"
      >
        <AlertCircle className="w-5 h-5 shrink-0" style={{ color: ui.crimsonText }} />
        <span className="text-sm sm:text-base font-semibold text-[#FECACA]">
          Canal prioritario de protección a la vida • Atención gratuita 24 horas en Colombia
        </span>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 items-center">
        <div className="lg:col-span-7">
          <h1
            className="font-bold tracking-[-0.035em] text-white"
            style={{ fontSize: 'clamp(2.4rem, 4.4vw, 3.8rem)', lineHeight: 1.07 }}
          >
            Su seguridad es lo primero.{' '}
            <span style={{ color: ui.neon }}>No está solo(a).</span>
          </h1>
          <p className="mt-5 text-lg sm:text-xl leading-relaxed max-w-[54ch]" style={{ color: ui.muted }}>
            Si usted o un familiar corre peligro físico hoy, no necesita hacer trámites ni llevar papeles previos. Comuníquese de inmediato con una autoridad de protección.
          </p>

          <button
            type="button"
            onClick={() => setWebScreen('W2')}
            className="mastra-focus mt-8 text-sm sm:text-base font-semibold text-[#D4D4D8] underline hover:text-white"
          >
            No estoy en emergencia inmediata — Continuar con mi consulta
          </button>
        </div>

        <div className="lg:col-span-5 space-y-3.5">
          <button
            type="button"
            onClick={() => notify('Conectando con Línea Nacional de Emergencias 123...')}
            style={{ backgroundColor: ui.silverBtnBg, color: ui.silverBtnText }}
            className="mastra-focus w-full min-h-[68px] px-6 rounded-full font-bold text-lg flex items-center justify-between"
          >
            <span className="flex items-center gap-3.5">
              <Phone className="w-5 h-5" />
              <span>Llamar al 123 Emergencias</span>
            </span>
            <ArrowUpRight className="w-5 h-5" />
          </button>

          <button
            type="button"
            onClick={() => notify('Conectando con Línea 155 Orientación por Violencia...')}
            style={{ backgroundColor: ui.crimsonBg, border: ui.crimsonBorder }}
            className="mastra-focus w-full min-h-[68px] px-6 rounded-full font-bold text-lg text-[#FECACA] flex items-center justify-between"
          >
            <span className="flex items-center gap-3.5">
              <ShieldAlert className="w-5 h-5 text-[#F87171]" />
              <span>Línea 155 Orientación Violencia</span>
            </span>
            <ArrowUpRight className="w-5 h-5" />
          </button>

          <button
            type="button"
            onClick={() => notify('Mostrando Comisaría de Familia de turno más cercana...')}
            style={{ backgroundColor: ui.card, border: ui.border }}
            className="mastra-focus w-full min-h-[68px] px-6 rounded-full font-bold text-lg text-white flex items-center justify-between"
          >
            <span className="flex items-center gap-3.5">
              <Building2 className="w-5 h-5 text-[#22C55E]" />
              <span>Comisaría de Familia cercana</span>
            </span>
            <ArrowUpRight className="w-5 h-5 text-[#A1A1AA]" />
          </button>
        </div>
      </div>
    </div>
  );

  // ==========================================================================
  // PANTALLA W6: CÓMO FUNCIONA, ÉTICA JURÍDICA Y FUENTES OFICIALES
  // ==========================================================================
  const renderW6 = () => (
    <div className="max-w-[1180px] mx-auto px-4 sm:px-8 pt-10 pb-20">
      <h1 className="text-3xl sm:text-5xl font-bold tracking-[-0.03em] text-white max-w-[22ch]">
        Una pregunta a la vez. Una ruta <span style={{ color: ui.neon }}>transparente</span>.
      </h1>

      <div className="mt-10 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {[
          { n: '01', t: 'Voz o texto natural', d: 'Adaptado a pausas del adulto mayor con lectura en voz alta.' },
          { n: '02', t: 'Búsqueda híbrida RAG', d: 'Consulta rutas de LegalApp MinJusticia + normas en ChromaDB.' },
          { n: '03', t: 'Cita expresa de ley', d: 'Explica por qué cada autoridad es competente según la norma.' },
          { n: '04', t: 'Remisión bajo 78%', d: 'Si falta certeza, se abstiene y remite a Personería gratuita.' },
        ].map((step) => (
          <div key={step.n} style={{ backgroundColor: ui.card, border: ui.border }} className="rounded-[22px] p-5">
            <span className="font-mono text-xs font-bold text-[#F3A853]">{step.n}</span>
            <h2 className="text-lg font-bold text-white mt-2">{step.t}</h2>
            <p className="text-sm mt-1.5 leading-relaxed" style={{ color: ui.muted }}>{step.d}</p>
          </div>
        ))}
      </div>

      <div className="mt-10 grid grid-cols-1 md:grid-cols-2 gap-6">
        <div style={{ backgroundColor: ui.card, border: ui.border }} className="rounded-[24px] p-6">
          <span className="text-xs font-bold uppercase tracking-wider px-3 py-1 rounded-full bg-[#22C55E]/15 text-[#22C55E]">
            Qué hacemos
          </span>
          <ul className="mt-4 space-y-3 text-base text-[#E4E4E7]">
            <li className="flex gap-2.5"><CheckCircle2 className="w-5 h-5 text-[#22C55E] shrink-0 mt-0.5" /><span>Orientamos sin costo hacia la entidad pública competente.</span></li>
            <li className="flex gap-2.5"><CheckCircle2 className="w-5 h-5 text-[#22C55E] shrink-0 mt-0.5" /><span>Mostramos todas las opciones legales cuando hay competencia concurrente.</span></li>
            <li className="flex gap-2.5"><CheckCircle2 className="w-5 h-5 text-[#22C55E] shrink-0 mt-0.5" /><span>Traducimos requisitos jurídicos a listas claras de documentos.</span></li>
          </ul>
        </div>

        <div style={{ backgroundColor: ui.crimsonBg, border: ui.crimsonBorder }} className="rounded-[24px] p-6">
          <span className="text-xs font-bold uppercase tracking-wider px-3 py-1 rounded-full bg-black/30 text-[#F87171]">
            Qué NO hacemos
          </span>
          <ul className="mt-4 space-y-3 text-base text-[#FECACA]">
            <li className="flex gap-2.5"><AlertCircle className="w-5 h-5 text-[#F87171] shrink-0 mt-0.5" /><span>No asesoramos ni tomamos decisiones estratégicas por el ciudadano.</span></li>
            <li className="flex gap-2.5"><AlertCircle className="w-5 h-5 text-[#F87171] shrink-0 mt-0.5" /><span>No inventamos artículos ni forzamos respuestas sin sustento.</span></li>
            <li className="flex gap-2.5"><AlertCircle className="w-5 h-5 text-[#F87171] shrink-0 mt-0.5" /><span>No almacenamos audios ni datos sensibles de identificación.</span></li>
          </ul>
        </div>
      </div>

      {/* Fuentes oficiales */}
      <div style={{ backgroundColor: ui.card, border: ui.border }} className="mt-10 rounded-[24px] p-6">
        <h2 className="text-xl font-bold text-white mb-4">Fuentes jurídicas verificadas</h2>
        <div className="divide-y divide-white/10 text-sm sm:text-base">
          {[
            { name: 'LegalApp — Ministerio de Justicia y del Derecho', status: 'Rutas de atención ciudadana', date: 'Dic 2026' },
            { name: 'SUIN-Juriscol — Sistema Único de Información Normativa', status: 'Leyes y decretos vigentes', date: 'Dic 2026' },
            { name: 'ChromaDB Vector Index Verificado', status: 'Fragmentos por artículo sin alucinación', date: 'Activo' },
          ].map((src, i) => (
            <div key={i} className="py-3.5 flex flex-wrap items-center justify-between gap-2">
              <span className="font-semibold text-white">{src.name}</span>
              <div className="flex items-center gap-4">
                <span style={{ color: ui.muted }}>{src.status}</span>
                <span className="font-mono text-xs px-2.5 py-1 rounded-full bg-white/5 text-[#22C55E]">{src.date}</span>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Acordeón FAQ */}
      <div className="mt-10 space-y-3">
        {[
          {
            q: '¿Por qué muestran dos entidades distintas en casos como alimentos?',
            a: 'Porque cobrar la deuda en un Juzgado de Familia y denunciar el delito en Fiscalía son dos derechos distintos con autoridades igualmente competentes. EntiApp le presenta ambas puertas con su ley para que usted decida sin recibir asesoría sesgada.',
          },
          {
            q: '¿Qué significa cuando aparece una fila roja del 62%?',
            a: 'Significa que su caso requiere revisar escrituras o pruebas físicas. Por seguridad jurídica, debajo del 78% de certeza activamos la remisión directa a Personería o Consultorio Jurídico gratuito.',
          },
        ].map((item, idx) => {
          const open = openFaq === idx;
          return (
            <div key={idx} style={{ backgroundColor: ui.card, border: ui.border }} className="rounded-2xl px-6">
              <button
                type="button"
                aria-expanded={open}
                onClick={() => setOpenFaq(open ? -1 : idx)}
                className="mastra-focus w-full py-4 flex items-center justify-between gap-4 text-left font-bold text-base sm:text-lg text-white"
              >
                <span>{item.q}</span>
                <ChevronDown className={`w-5 h-5 shrink-0 transition-transform ${open ? 'rotate-180' : ''}`} />
              </button>
              {open && (
                <p className="pb-5 text-sm sm:text-base leading-relaxed" style={{ color: ui.muted }}>
                  {item.a}
                </p>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );

  // ==========================================================================
  // PANTALLA W7: OBSERVATORIO ANÓNIMO GOVTECH (ESTÉTICA ANALÍTICA MASTRA)
  // ==========================================================================
  const renderW7 = () => (
    <div className="max-w-[1280px] mx-auto px-4 sm:px-8 pt-10 pb-20">
      <div className="flex flex-wrap items-end justify-between gap-4 mb-8">
        <div>
          <span className="text-xs font-mono uppercase tracking-wider px-3 py-1 rounded-full bg-white/5 text-[#F3A853]">
            Datos 100% anónimos • Sin audios ni relatos personales
          </span>
          <h1 className="text-3xl sm:text-5xl font-bold tracking-[-0.03em] text-white mt-3">
            Observatorio ciudadano <span className="text-lg font-normal text-[#71717A]">(datos de ejemplo)</span>
          </h1>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <select
            aria-label="Filtrar por región"
            value={obsRegion}
            onChange={(e) => setObsRegion(e.target.value)}
            style={{ backgroundColor: ui.card, border: ui.border }}
            className="mastra-focus h-11 px-4 rounded-full text-sm font-semibold text-white"
          >
            <option>Todas las regiones (ejemplo)</option>
            <option>Región Andina (ejemplo)</option>
            <option>Región Caribe (ejemplo)</option>
            <option>Amazonía y Orinoquía (ejemplo)</option>
          </select>

          <button
            type="button"
            onClick={() => notify('Descargando CSV anónimo de ejemplo para Ministerio de Justicia...')}
            style={{ backgroundColor: ui.silverBtnBg, color: ui.silverBtnText }}
            className="mastra-focus h-11 px-5 rounded-full text-sm font-bold inline-flex items-center gap-2"
          >
            <Download className="w-4 h-4" />
            <span>Descargar CSV</span>
          </button>
        </div>
      </div>

      {/* 3 KPIs estilo Mastra con etiqueta explícita "ejemplo" */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-8">
        {[
          { val: '14,820', color: '#FFFFFF', label: 'Consultas ciudadanas orientadas' },
          { val: '94.6%', color: '#22C55E', label: 'Enrutadas con certeza verificada (≥78%)' },
          { val: '18.4%', color: '#F87171', label: 'Remitidas a Personería / abogado humano' },
        ].map((k, i) => (
          <div key={i} style={{ backgroundColor: ui.card, border: ui.border }} className="rounded-[24px] p-6">
            <div className="flex items-center justify-between">
              <span className="font-mono text-4xl sm:text-5xl font-bold" style={{ color: k.color }}>
                {k.val}
              </span>
              <span className="text-[11px] font-mono uppercase px-2.5 py-1 rounded-full bg-white/5 text-[#A1A1AA]">
                ejemplo
              </span>
            </div>
            <p className="mt-3 text-sm sm:text-base" style={{ color: ui.muted }}>{k.label}</p>
          </div>
        ))}
      </div>

      {/* Barras horizontales + Mapa de Colombia oscuro */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 mb-8">
        <div style={{ backgroundColor: ui.card, border: ui.border }} className="lg:col-span-7 rounded-[24px] p-6">
          <h2 className="text-xl font-bold text-white mb-5">
            Problemas más consultados <span className="text-xs font-mono text-[#71717A]">(ejemplo)</span>
          </h2>
          <div className="space-y-4">
            {[
              { name: 'Medicamentos y tratamientos EPS', pct: 36, color: '#22C55E' },
              { name: 'Incumplimiento cuota de alimentos', pct: 25, color: '#38BDF8' },
              { name: 'Conflictos de arriendo y vivienda', pct: 17, color: '#C084FC' },
              { name: 'Sucesiones sin escrituras (Remisión)', pct: 12, color: '#F87171' },
              { name: 'Convivencia vecinal y ruido', pct: 10, color: '#F3A853' },
            ].map((b, i) => (
              <div key={i}>
                <div className="flex justify-between text-sm font-medium mb-1.5">
                  <span className="text-[#E4E4E7]">{b.name}</span>
                  <span className="font-mono text-white">{b.pct}% (ejemplo)</span>
                </div>
                <div className="w-full h-2.5 rounded-full bg-white/5 overflow-hidden">
                  <div className="h-full rounded-full" style={{ width: `${b.pct * 2.4}%`, backgroundColor: b.color }} />
                </div>
              </div>
            ))}
          </div>
        </div>

        <div style={{ backgroundColor: ui.card, border: ui.border }} className="lg:col-span-5 rounded-[24px] p-6 flex flex-col justify-between">
          <div>
            <h2 className="text-xl font-bold text-white">Cobertura territorial <span className="text-xs font-mono text-[#71717A]">(ejemplo)</span></h2>
            <p className="text-xs mt-1 mb-4" style={{ color: ui.muted }}>
              Demanda de rutas y zonas con prioridad de asistente offline
            </p>
          </div>
          <DarkColombiaMapSVG />
          <div className="mt-4 pt-3 flex items-center justify-between text-xs text-[#A1A1AA]" style={{ borderTop: ui.borderSubtle }}>
            <span className="flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-full bg-[#22C55E]" /> Alta densidad (ejemplo)</span>
            <span className="flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-full bg-[#F87171]" /> Prioridad offline (ejemplo)</span>
          </div>
        </div>
      </div>

      {/* Tabla de Evaluación de Rutas estilo Mastra Evals */}
      <div style={{ backgroundColor: '#0D0D10', border: ui.border }} className="rounded-[24px] p-6">
        <h2 className="text-xl font-bold text-white mb-4">
          Auditoría de enrutamiento y umbral de certeza <span className="text-xs font-mono text-[#71717A]">(ejemplo)</span>
        </h2>
        <div className="space-y-2 text-sm">
          {[
            { n: 1, tag: 'eval', route: 'EPS → Supersalud (Ley 1751/2015 Art. 10)', vol: '5,335 casos (ejemplo)', score: '100%', alert: false },
            { n: 2, tag: 'eval', route: 'Herencia ilíquida + posesión → Abstención y remisión a Personería', vol: '1,778 casos (ejemplo)', score: '62%', alert: true },
            { n: 3, tag: 'eval', route: 'Juzgado de Familia vs. Fiscalía (Competencia concurrente alimentos)', vol: '3,705 casos (ejemplo)', score: '98.2%', alert: false },
            { n: 4, tag: 'eval', route: 'Inspección de Policía — Mediación convivencia (Ley 1801/2016)', vol: '1,482 casos (ejemplo)', score: '96.4%', alert: false },
          ].map((r) => (
            <div
              key={r.n}
              style={
                r.alert
                  ? { backgroundColor: ui.crimsonBg, border: ui.crimsonBorder }
                  : { backgroundColor: '#121216', border: ui.borderSubtle }
              }
              className="px-4 py-3 rounded-xl flex flex-wrap items-center justify-between gap-3"
            >
              <div className="flex items-center gap-3">
                <span className="font-mono text-xs text-[#71717A]">{r.n}</span>
                {r.alert ? (
                  <AlertCircle className="w-4 h-4 text-[#F87171]" />
                ) : (
                  <CircleDot className="w-4 h-4 text-[#22C55E]" />
                )}
                <span className="font-mono text-xs text-[#8E8E93]">{r.tag}</span>
                <span className={r.alert ? 'text-[#FECACA] font-semibold' : 'text-white font-medium'}>
                  {r.route}
                </span>
              </div>
              <div className="flex items-center gap-5">
                <span className="text-xs text-[#A1A1AA]">{r.vol}</span>
                <span className={`font-mono font-bold ${r.alert ? 'text-[#F87171]' : 'text-white'}`}>
                  {r.score}
                </span>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );

  // ==========================================================================
  // PANTALLA W8: AYUDA Y CONTROLES DE ACCESIBILIDAD
  // ==========================================================================
  const renderW8 = () => (
    <div className="max-w-[880px] mx-auto px-4 sm:px-8 pt-10 pb-20">
      <h1 className="text-3xl sm:text-5xl font-bold tracking-[-0.03em] text-white mb-2">
        Accesibilidad y voz
      </h1>
      <p className="text-base sm:text-lg mb-8" style={{ color: ui.muted }}>
        Diseñado para que adultos mayores y líderes comunitarios consulten sin barreras visuales ni tecnológicas.
      </p>

      <div className="space-y-4">
        <div style={{ backgroundColor: ui.card, border: ui.border }} className="rounded-[22px] p-6">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <label htmlFor="w8-font" className="font-bold text-lg text-white block">
                Tamaño del texto ({fontScalePx}px)
              </label>
              <span className="text-sm" style={{ color: ui.muted }}>Escala toda la aplicación de inmediato</span>
            </div>
            <input
              id="w8-font"
              type="range"
              min={0}
              max={3}
              step={1}
              value={fontStep}
              onChange={(e) => setFontStep(Number(e.target.value))}
              className="w-52 accent-[#22C55E]"
            />
          </div>
        </div>

        <div style={{ backgroundColor: ui.card, border: ui.border }} className="rounded-[22px] p-6 flex flex-wrap items-center justify-between gap-4">
          <div>
            <span className="font-bold text-lg text-white block">Alto contraste extremo (AAA)</span>
            <span className="text-sm" style={{ color: ui.muted }}>Bordes blancos de 2px sobre negro puro #000000</span>
          </div>
          <button
            type="button"
            onClick={() => setHighContrast((v) => !v)}
            style={{
              backgroundColor: highContrast ? ui.neon : '#1C1C21',
              color: highContrast ? '#052E16' : '#FFFFFF',
              border: ui.border,
            }}
            className="mastra-focus min-h-[48px] px-6 rounded-full font-bold text-sm"
          >
            {highContrast ? 'Activado' : 'Activar alto contraste'}
          </button>
        </div>

        <div style={{ backgroundColor: ui.card, border: ui.border }} className="rounded-[22px] p-6 flex flex-wrap items-center justify-between gap-4">
          <div>
            <label htmlFor="w8-rate" className="font-bold text-lg text-white block">
              Velocidad de lectura por voz ({voiceRate}x)
            </label>
            <span className="text-sm" style={{ color: ui.muted }}>Ajuste una cadencia pausada para anotar direcciones</span>
          </div>
          <div className="flex items-center gap-3">
            <input
              id="w8-rate"
              type="range"
              min={0.75}
              max={1.25}
              step={0.05}
              value={voiceRate}
              onChange={(e) => setVoiceRate(Number(e.target.value))}
              className="w-40 accent-[#22C55E]"
            />
            <button
              type="button"
              onClick={() => handleSpeak('Prueba de voz en EntiApp. Le decimos a qué puerta tocar con calma y claridad.')}
              style={{ backgroundColor: ui.silverBtnBg, color: ui.silverBtnText }}
              className="mastra-focus h-11 px-5 rounded-full font-bold text-sm"
            >
              Probar voz
            </button>
          </div>
        </div>

        <div style={{ backgroundColor: ui.card, border: ui.border }} className="rounded-[22px] p-6 flex flex-wrap items-center justify-between gap-4">
          <div>
            <span className="font-bold text-lg text-white block">Lenguaje ciudadano sencillo</span>
            <span className="text-sm" style={{ color: ui.muted }}>Explica cada artículo legal sin tecnicismos confusos</span>
          </div>
          <button
            type="button"
            onClick={() => setSimpleWords((v) => !v)}
            style={{
              backgroundColor: simpleWords ? 'rgba(34,197,94,0.18)' : '#1C1C21',
              color: simpleWords ? ui.neon : '#FFFFFF',
              border: ui.border,
            }}
            className="mastra-focus min-h-[48px] px-6 rounded-full font-bold text-sm"
          >
            {simpleWords ? 'Siempre activo' : 'Estándar'}
          </button>
        </div>
      </div>
    </div>
  );

  // ==========================================================================
  // SIMULADOR MÓVIL 390×844 (M1 a M7) CON LA MISMA ESTÉTICA MASTRA DARK
  // ==========================================================================
  const renderMobileSimulator = () => (
    <div className="py-8 px-4 flex flex-col items-center">
      {/* Píldoras de salto directo M1..M7 */}
      <div className="max-w-[760px] w-full mb-6 flex flex-wrap items-center justify-center gap-1.5">
        {[
          { id: 'M1', label: 'M1 Inicio' },
          { id: 'M2', label: 'M2 Escuchando' },
          { id: 'M3', label: 'M3 Pregunta' },
          { id: 'M4', label: 'M4 Su Ruta' },
          { id: 'M5', label: 'M5 Offline' },
          { id: 'M6', label: 'M6 Emergencia' },
          { id: 'M7', label: 'M7 Ajustes' },
        ].map((m) => (
          <button
            key={m.id}
            type="button"
            onClick={() => {
              setMobileScreen(m.id);
              setIsListening(m.id === 'M2');
            }}
            style={{
              backgroundColor: mobileScreen === m.id ? '#E4E4E7' : ui.card,
              color: mobileScreen === m.id ? '#09090B' : '#A1A1AA',
              border: ui.border,
            }}
            className="mastra-focus px-3.5 py-1.5 rounded-full text-xs font-bold"
          >
            {m.label}
          </button>
        ))}
      </div>

      {/* Marco realista 390×844 en estética Mastra Dark */}
      <div
        style={{
          backgroundColor: ui.canvas,
          border: highContrast ? '3px solid #FFFFFF' : '3px solid #27272A',
          boxShadow: '0 30px 80px rgba(0,0,0,0.9)',
          width: '100%',
          maxWidth: '394px',
          minHeight: '844px',
        }}
        className="rounded-[44px] flex flex-col justify-between overflow-hidden relative"
      >
        {/* Barra superior móvil + Mini pestaña colgante ámbar Mastra */}
        <div>
          <div className="px-6 pt-3 pb-1.5 flex items-center justify-between text-[11px] font-mono text-[#A1A1AA]">
            <span>9:41</span>
            <span className="w-20 h-4 rounded-full bg-black border border-white/10" />
            <span>5G • PWA</span>
          </div>

          <div className="px-4 py-2.5 flex items-center justify-between" style={{ borderBottom: ui.border }}>
            <button
              type="button"
              onClick={() => {
                setIsListening(false);
                setMobileScreen('M1');
              }}
              className="mastra-focus flex items-center gap-2"
            >
              <span className="w-6 h-6 rounded-md bg-white text-black font-black text-xs flex items-center justify-center">
                eA
              </span>
              <span className="font-bold text-white text-lg tracking-tight">entiapp</span>
            </button>

            <div className="flex items-center gap-1">
              <button
                type="button"
                onClick={() => setFontStep((s) => (s + 1) % 4)}
                style={{ backgroundColor: ui.card, border: ui.border }}
                className="mastra-focus px-2.5 h-8 rounded-full text-xs font-bold text-white"
              >
                A+
              </button>
              <button
                type="button"
                onClick={() => handleSpeak()}
                style={{
                  backgroundColor: isSpeaking ? ui.neon : '#18181C',
                  color: isSpeaking ? '#052E16' : '#FFFFFF',
                  border: ui.border,
                }}
                className="mastra-focus px-3 h-8 rounded-full text-xs font-bold inline-flex items-center gap-1"
              >
                <Volume2 className="w-3.5 h-3.5" />
                <span>{isSpeaking ? 'Stop' : 'Voz'}</span>
              </button>
            </div>
          </div>

          {/* Mini pestaña colgante ámbar bajo el header móvil */}
          <div className="px-5 flex justify-start">
            <div
              style={{ backgroundColor: ui.amber, color: '#0A0A0B' }}
              className="px-3.5 py-1 rounded-b-xl text-[11px] font-bold inline-flex items-center gap-1.5"
            >
              <span>Orientación oficial gratuita</span>
              <ArrowRight className="w-3 h-3" />
            </div>
          </div>
        </div>

        {/* Contenido dinámico M1–M7 */}
        <div className="flex-1 px-5 py-5 flex flex-col justify-between overflow-y-auto">
          {/* M1: HOME MÓVIL */}
          {mobileScreen === 'M1' && (
            <div>
              <h1 className="text-3xl font-bold tracking-[-0.03em] text-white leading-tight">
                ¿A qué puerta <span style={{ color: ui.neon }}>toco</span>?
              </h1>
              <p className="text-sm mt-2" style={{ color: ui.muted }}>
                Cuéntenos qué le pasó con calma. Le decimos a qué entidad ir y qué llevar.
              </p>

              {/* Tarjeta oscura en arco/elevada con píldora plateada gigante de micrófono */}
              <div
                style={{ backgroundColor: ui.cardElevated, border: ui.border }}
                className="mt-5 rounded-[28px] p-5 text-center"
              >
                <div className="w-16 h-16 rounded-full bg-white/10 mx-auto flex items-center justify-center text-[#22C55E] mb-4">
                  <Mic className="w-8 h-8" />
                </div>
                <button
                  type="button"
                  onClick={() => {
                    setIsListening(true);
                    setMobileScreen('M2');
                  }}
                  style={{ backgroundColor: ui.silverBtnBg, color: ui.silverBtnText }}
                  className="mastra-focus w-full min-h-[56px] rounded-full font-bold text-lg inline-flex items-center justify-center gap-2"
                >
                  <Mic className="w-5 h-5" />
                  <span>Toque y hable</span>
                </button>
                <button
                  type="button"
                  onClick={() => setMobileScreen('M3')}
                  style={{ backgroundColor: '#111114', border: '1px solid rgba(255,255,255,0.16)' }}
                  className="mastra-focus w-full min-h-[50px] mt-2.5 rounded-full font-semibold text-sm text-white inline-flex items-center justify-center gap-1.5"
                >
                  <span>Prefiero escribir</span>
                  <ArrowUpRight className="w-4 h-4 text-[#A1A1AA]" />
                </button>
              </div>

              {/* Lista oscura de situaciones frecuentes */}
              <div className="mt-6">
                <p className="text-xs font-semibold uppercase tracking-wider text-[#8E8E93] mb-2.5">
                  Situaciones frecuentes
                </p>
                <div className="space-y-2">
                  {QUICK_SITUATIONS.slice(0, 5).map((s) => {
                    const IconComp = s.icon;
                    return (
                      <button
                        key={s.id}
                        type="button"
                        onClick={() => {
                          switchCase(s.caseKey);
                          setMobileScreen('M3');
                        }}
                        style={{
                          backgroundColor: s.isCrimson ? ui.crimsonBg : ui.card,
                          border: s.isCrimson ? ui.crimsonBorder : ui.border,
                        }}
                        className="mastra-focus w-full min-h-[54px] px-4 py-2.5 rounded-2xl flex items-center justify-between text-left"
                      >
                        <span className="flex items-center gap-3">
                          <IconComp className={`w-4 h-4 ${s.isCrimson ? 'text-[#F87171]' : 'text-[#22C55E]'}`} />
                          <span className="text-sm font-semibold text-white">{s.label}</span>
                        </span>
                        <ArrowRight className="w-4 h-4 text-[#71717A]" />
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="mt-5 pt-3 flex items-center justify-between text-xs text-[#A1A1AA]" style={{ borderTop: ui.borderSubtle }}>
                <button type="button" onClick={() => setMobileScreen('M5')} className="underline">Modo Offline</button>
                <button type="button" onClick={() => setMobileScreen('M6')} className="text-[#F87171] font-semibold underline">Emergencia 123</button>
                <button type="button" onClick={() => setMobileScreen('M7')} className="underline">Ajustes</button>
              </div>
            </div>
          )}

          {/* M2: ESCUCHANDO MÓVIL */}
          {mobileScreen === 'M2' && (
            <div className="flex-1 flex flex-col justify-between">
              <div>
                <span className="text-xs font-mono text-[#22C55E]">● Micrófono activo</span>
                <h1 className="text-2xl font-bold text-white mt-1">Estoy escuchando...</h1>
                <p className="text-sm mt-1" style={{ color: ui.muted }}>
                  Hable despacio, como se lo contaría a un vecino.
                </p>
              </div>

              <div
                style={{ backgroundColor: ui.cardElevated, border: ui.border }}
                className="my-5 rounded-[28px] py-10 flex flex-col items-center justify-center relative"
              >
                <div className="w-32 h-32 rounded-full border border-[#22C55E]/30 flex items-center justify-center animate-pulse">
                  <div className="w-20 h-20 rounded-full bg-[#22C55E]/20 border border-[#22C55E] flex items-center justify-center text-[#22C55E]">
                    <Mic className="w-9 h-9" />
                  </div>
                </div>
              </div>

              <div
                style={{ backgroundColor: ui.card, border: ui.border }}
                className="rounded-2xl p-4 mb-5"
              >
                <p className="text-base leading-relaxed text-[#E4E4E7]">
                  {livePhrases.slice(0, Math.max(2, transcriptIndex)).map((p, idx, arr) => (
                    <span
                      key={idx}
                      style={
                        idx === arr.length - 1
                          ? {
                              textDecoration: 'underline',
                              textDecorationColor: ui.amber,
                              textDecorationThickness: '3px',
                              color: '#FFFFFF',
                              fontWeight: 700,
                            }
                          : undefined
                      }
                    >
                      {p}{' '}
                    </span>
                  ))}
                </p>
              </div>

              <div className="space-y-2.5">
                <button
                  type="button"
                  onClick={() => {
                    setIsListening(false);
                    setMobileScreen('M3');
                  }}
                  style={{ backgroundColor: ui.silverBtnBg, color: ui.silverBtnText }}
                  className="mastra-focus w-full min-h-[54px] rounded-full font-bold text-base"
                >
                  Terminé de hablar
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setIsListening(false);
                    setMobileScreen('M1');
                  }}
                  className="mastra-focus w-full py-2.5 text-sm font-semibold text-[#A1A1AA]"
                >
                  Cancelar
                </button>
              </div>
            </div>
          )}

          {/* M3: PREGUNTA ACLARATORIA MÓVIL */}
          {mobileScreen === 'M3' && (
            <div>
              <div className="flex items-center justify-between text-xs font-semibold mb-2">
                <span style={{ color: ui.amber }}>Paso 2 de 4</span>
                <button
                  type="button"
                  onClick={() => handleSpeak(activeCase.question)}
                  className="text-[#22C55E] inline-flex items-center gap-1 font-bold"
                >
                  <Volume2 className="w-3.5 h-3.5" />
                  <span>Escuchar pregunta</span>
                </button>
              </div>
              <div className="w-full h-1 rounded-full bg-white/10 mb-5">
                <div className="w-1/2 h-1 rounded-full bg-[#22C55E]" />
              </div>

              <h1 className="text-2xl font-bold text-white leading-snug mb-5">
                {activeCase.question}
              </h1>

              <div className="space-y-2.5">
                {activeCase.options.map((o) => (
                  <button
                    key={o.id}
                    type="button"
                    onClick={() => {
                      setSelectedOptionId(o.id);
                      setMobileScreen('M4');
                    }}
                    style={{ backgroundColor: ui.card, border: ui.border }}
                    className="mastra-focus w-full min-h-[60px] px-4 py-3 rounded-2xl flex items-center justify-between text-left hover:border-white/30"
                  >
                    <span className="font-semibold text-sm text-white pr-2">{o.label}</span>
                    <ArrowRight className="w-4 h-4 text-[#A1A1AA] shrink-0" />
                  </button>
                ))}
              </div>

              <button
                type="button"
                onClick={() => {
                  setIsListening(true);
                  setMobileScreen('M2');
                }}
                style={{ backgroundColor: '#16161A', border: '1px solid rgba(255,255,255,0.16)' }}
                className="mastra-focus w-full min-h-[52px] mt-5 rounded-full font-bold text-sm text-white inline-flex items-center justify-center gap-2"
              >
                <Mic className="w-4 h-4 text-[#22C55E]" />
                <span>Responder hablando</span>
              </button>
            </div>
          )}

          {/* M4: SU RUTA EN MÓVIL */}
          {mobileScreen === 'M4' && (
            <div className="space-y-4">
              <div style={{ backgroundColor: ui.cardElevated, border: ui.border }} className="rounded-[22px] p-4">
                <div className="flex items-center justify-between text-[11px] font-mono mb-2">
                  <span style={{ color: ui.amber }}>SU RUTA OFICIAL</span>
                  <span style={{ color: activeCase.isLowCertainty ? ui.crimsonText : ui.neon }}>
                    Certeza {activeCase.certainty}%
                  </span>
                </div>
                <h1 className="text-lg font-bold text-white leading-snug">
                  {activeCase.routeHeadline}
                </h1>
              </div>

              {/* Aviso Antes de seguir en carmesí Mastra */}
              <div style={{ backgroundColor: ui.crimsonBg, border: ui.crimsonBorder }} className="rounded-2xl p-3.5">
                <p className="text-xs font-bold text-[#FECACA]">{activeCase.priorStep.title}</p>
                <p className="text-xs text-[#FCA5A5] mt-1 leading-relaxed">{activeCase.priorStep.text}</p>
              </div>

              {/* Tarjetas 01, 02 */}
              {activeCase.authorities.map((a) => (
                <div key={a.num} style={{ backgroundColor: ui.card, border: ui.border }} className="rounded-2xl p-4">
                  <div className="flex items-center justify-between text-xs font-mono mb-1.5">
                    <span className="px-2 py-0.5 rounded-full bg-white/10 text-white">Puerta {a.num}</span>
                    <span style={{ color: a.scoreColor }}>{a.score}</span>
                  </div>
                  <h2 className="font-bold text-base text-white">{a.entity}</h2>
                  <p className="text-xs text-[#D4D4D8] mt-1">{a.purpose}</p>
                  <p className="text-[11px] font-mono text-[#22C55E] mt-2">{a.norm}</p>
                </div>
              ))}

              {/* Checklist compacto */}
              <div style={{ backgroundColor: ui.card, border: ui.border }} className="rounded-2xl p-4">
                <h3 className="font-bold text-sm text-white mb-2.5">Qué llevar</h3>
                <div className="space-y-2">
                  {checklist.map((c) => (
                    <button
                      key={c.id}
                      type="button"
                      onClick={() => toggleCheck(c.id)}
                      className="w-full flex items-center gap-2.5 text-left text-xs text-[#E4E4E7]"
                    >
                      <span
                        className="w-5 h-5 rounded flex items-center justify-center shrink-0"
                        style={{
                          backgroundColor: c.checked ? ui.neon : 'transparent',
                          border: c.checked ? 'none' : '1px solid #71717A',
                          color: '#052E16',
                        }}
                      >
                        {c.checked && <Check className="w-3.5 h-3.5 stroke-[3]" />}
                      </span>
                      <span>{c.label}</span>
                    </button>
                  ))}
                </div>
              </div>

              {/* Barra inferior sticky con píldora plateada + oscura */}
              <div className="sticky bottom-0 pt-2 pb-1 grid grid-cols-2 gap-2" style={{ backgroundColor: ui.canvas }}>
                <button
                  type="button"
                  onClick={() => handleSpeak(activeCase.voiceSummary)}
                  style={{ backgroundColor: ui.silverBtnBg, color: ui.silverBtnText }}
                  className="mastra-focus min-h-[48px] rounded-full font-bold text-xs inline-flex items-center justify-center gap-1.5"
                >
                  <Volume2 className="w-4 h-4" />
                  <span>Escuchar ruta</span>
                </button>
                <button
                  type="button"
                  onClick={() => notify('Enviando resumen de ruta a WhatsApp...')}
                  style={{ backgroundColor: '#16161A', border: '1px solid rgba(255,255,255,0.18)' }}
                  className="mastra-focus min-h-[48px] rounded-full font-bold text-xs text-white inline-flex items-center justify-center gap-1"
                >
                  <span>WhatsApp</span>
                  <ArrowUpRight className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
          )}

          {/* M5: OFFLINE MÓVIL */}
          {mobileScreen === 'M5' && (
            <div>
              <div
                style={{ backgroundColor: 'rgba(243,168,83,0.15)', border: '1px solid rgba(243,168,83,0.35)' }}
                className="rounded-xl p-3 mb-4 flex items-center gap-2 text-xs font-semibold text-[#F3A853]"
              >
                <WifiOff className="w-4 h-4 shrink-0" />
                <span>Sin conexión. Asistente guiado activo.</span>
              </div>
              <h1 className="text-2xl font-bold text-white mb-4">¿Qué problema tiene?</h1>
              <div className="grid grid-cols-2 gap-2.5">
                {[
                  { l: 'Salud / EPS', i: Pill, k: 'medicamentos' },
                  { l: 'Alimentos', i: Users, k: 'alimentos' },
                  { l: 'Deudas', i: Wallet, k: 'alimentos' },
                  { l: 'Arriendo', i: Home, k: 'medicamentos' },
                  { l: 'Vecinos', i: VolumeX, k: 'medicamentos' },
                  { l: 'Herencias', i: HelpCircle, k: 'incertidumbre' },
                ].map((g, idx) => {
                  const Ic = g.i;
                  return (
                    <button
                      key={idx}
                      type="button"
                      onClick={() => {
                        switchCase(g.k);
                        setMobileScreen('M3');
                      }}
                      style={{ backgroundColor: ui.card, border: ui.border }}
                      className="mastra-focus min-h-[98px] p-4 rounded-2xl flex flex-col justify-between text-left"
                    >
                      <Ic className="w-5 h-5 text-[#22C55E]" />
                      <span className="font-bold text-sm text-white">{g.l}</span>
                    </button>
                  );
                })}
              </div>
            </div>
          )}

          {/* M6: EMERGENCIA MÓVIL */}
          {mobileScreen === 'M6' && (
            <div className="flex-1 flex flex-col justify-between">
              <div>
                <div style={{ backgroundColor: ui.crimsonBg, border: ui.crimsonBorder }} className="rounded-xl px-3.5 py-2 mb-4 inline-flex items-center gap-2 text-xs font-bold text-[#F87171]">
                  <AlertCircle className="w-4 h-4" />
                  <span>Protección inmediata 24/7</span>
                </div>
                <h1 className="text-3xl font-bold text-white leading-tight">
                  Su seguridad es lo primero.
                </h1>
                <p className="text-sm mt-2" style={{ color: ui.muted }}>
                  No está solo(a). Toque un botón para comunicarse gratis:
                </p>

                <div className="mt-6 space-y-3">
                  <button
                    type="button"
                    onClick={() => notify('Marcando 123 Emergencias...')}
                    style={{ backgroundColor: ui.silverBtnBg, color: ui.silverBtnText }}
                    className="w-full min-h-[56px] rounded-full font-bold text-base inline-flex items-center justify-center gap-2"
                  >
                    <Phone className="w-4 h-4" />
                    <span>Llamar 123 Emergencias</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => notify('Marcando Línea 155...')}
                    style={{ backgroundColor: ui.crimsonBg, border: ui.crimsonBorder }}
                    className="w-full min-h-[56px] rounded-full font-bold text-base text-[#FECACA] inline-flex items-center justify-center gap-2"
                  >
                    <ShieldAlert className="w-4 h-4 text-[#F87171]" />
                    <span>Línea 155 Violencia</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => notify('Buscando Comisaría de Familia cercana...')}
                    style={{ backgroundColor: ui.card, border: ui.border }}
                    className="w-full min-h-[56px] rounded-full font-bold text-base text-white inline-flex items-center justify-center gap-2"
                  >
                    <Building2 className="w-4 h-4 text-[#22C55E]" />
                    <span>Comisaría más cercana</span>
                  </button>
                </div>
              </div>

              <button
                type="button"
                onClick={() => setMobileScreen('M1')}
                className="py-3 text-xs font-semibold text-[#A1A1AA] underline text-left"
              >
                Continuar con mi caso
              </button>
            </div>
          )}

          {/* M7: AJUSTES MÓVIL */}
          {mobileScreen === 'M7' && (
            <div className="space-y-3.5">
              <h1 className="text-2xl font-bold text-white mb-2">Ajustes y accesibilidad</h1>
              <div style={{ backgroundColor: ui.card, border: ui.border }} className="rounded-2xl p-4">
                <label className="text-sm font-bold text-white block mb-2">
                  Tamaño de letra ({fontScalePx}px)
                </label>
                <input
                  type="range"
                  min={0}
                  max={3}
                  value={fontStep}
                  onChange={(e) => setFontStep(Number(e.target.value))}
                  className="w-full accent-[#22C55E]"
                />
              </div>

              <div style={{ backgroundColor: ui.card, border: ui.border }} className="rounded-2xl p-4 flex items-center justify-between">
                <span className="text-sm font-bold text-white">Alto contraste</span>
                <button
                  type="button"
                  onClick={() => setHighContrast((v) => !v)}
                  className="px-4 py-1.5 rounded-full text-xs font-bold bg-white text-black"
                >
                  {highContrast ? 'Activo' : 'Activar'}
                </button>
              </div>

              <div style={{ backgroundColor: ui.card, border: ui.border }} className="rounded-2xl p-4">
                <label className="text-sm font-bold text-white block mb-2">
                  Velocidad de voz ({voiceRate}x)
                </label>
                <input
                  type="range"
                  min={0.75}
                  max={1.25}
                  step={0.05}
                  value={voiceRate}
                  onChange={(e) => setVoiceRate(Number(e.target.value))}
                  className="w-full accent-[#22C55E]"
                />
              </div>

              <p className="text-xs text-[#71717A] pt-2">
                Privacidad garantizada: no guardamos su audio. Orientación basada en LegalApp MinJusticia.
              </p>
            </div>
          )}
        </div>

        {/* Home indicator */}
        <div className="py-2.5 flex justify-center">
          <div className="w-28 h-1 rounded-full bg-white/25" />
        </div>
      </div>
    </div>
  );

  // ==========================================================================
  // PESTAÑA 3: DESIGN SYSTEM MASTRA DARK + CONTRATO JSON FASTAPI/CHROMADB
  // ==========================================================================
  const renderDesignSystemTab = () => (
    <div className="max-w-[1200px] mx-auto px-4 sm:px-8 pt-10 pb-20 space-y-12">
      <div>
        <span className="text-xs font-mono uppercase px-3 py-1 rounded-full bg-white/5 text-[#22C55E]">
          Developer Handoff • Tailwind CSS + FastAPI Structured Output
        </span>
        <h1 className="text-3xl sm:text-5xl font-bold tracking-[-0.03em] text-white mt-3">
          Sistema de Diseño EntiApp (Mastra Dark)
        </h1>
      </div>

      {/* Tokens de color exactos de la referencia */}
      <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
        {[
          { name: 'Pitch Canvas', hex: '#080809', role: 'Fondo global ultra limpio' },
          { name: 'Elevated Surface', hex: '#121215', role: 'Tarjetas flotantes con border white/9 y radius 24px' },
          { name: 'Mastra Hanging Amber', hex: '#F3A853', role: 'Pestaña colgante superior y subrayado de voz en vivo' },
          { name: 'Electric Neon Green', hex: '#22C55E', role: 'Palabra clave en subtítulo y scores de certeza ≥78%' },
          { name: 'Silver Pill CTA', hex: '#E4E4E7', role: 'Botón primario rounded-full con texto #09090B' },
          { name: 'Crimson Abstention Row', hex: '#3B181A', role: 'Filas de baja certeza (<78%), pasos previos y alertas (#F87171)' },
        ].map((tok) => (
          <div key={tok.hex} style={{ backgroundColor: ui.card, border: ui.border }} className="rounded-[22px] p-5">
            <div
              className="h-14 rounded-xl mb-3 flex items-center px-4 font-mono text-xs font-bold"
              style={{
                backgroundColor: tok.hex,
                color: tok.hex === '#E4E4E7' || tok.hex === '#F3A853' || tok.hex === '#22C55E' ? '#09090B' : '#FFFFFF',
                border: '1px solid rgba(255,255,255,0.15)',
              }}
            >
              {tok.hex}
            </div>
            <p className="font-bold text-white">{tok.name}</p>
            <p className="text-xs mt-1" style={{ color: ui.muted }}>{tok.role}</p>
          </div>
        ))}
      </section>

      {/* tailwind.config.js + Esquema JSON para equipo Derecho/Sistemas */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div style={{ backgroundColor: ui.card, border: ui.border }} className="rounded-[24px] p-6">
          <h2 className="text-lg font-bold text-white mb-3">1. Configuración Tailwind CSS</h2>
          <pre className="p-4 rounded-xl bg-[#070708] text-xs font-mono text-[#D4D4D8] overflow-x-auto leading-relaxed">
{`// tailwind.config.js — EntiApp (Mastra Dark Theme)
module.exports = {
  theme: {
    extend: {
      colors: {
        canvas: '#080809',
        surface: '#121215',
        surfaceHigh: '#16161A',
        amberTab: '#F3A853',
        neonAccent: '#22C55E',
        silverPill: '#E4E4E7',
        crimsonRow: '#3B181A',
        crimsonText: '#F87171',
      },
      borderRadius: {
        card: '24px',
        pill: '9999px',
      },
    },
  },
};`}
          </pre>
        </div>

        <div style={{ backgroundColor: ui.card, border: ui.border }} className="rounded-[24px] p-6">
          <h2 className="text-lg font-bold text-white mb-3">2. Contrato JSON (FastAPI + LegalApp + ChromaDB)</h2>
          <pre className="p-4 rounded-xl bg-[#070708] text-xs font-mono text-[#34D399] overflow-x-auto leading-relaxed">
{`{
  "certeza_score": 98.2,
  "supera_umbral_78": true,
  "resumen_tts_adulto_mayor": "Tiene dos puertas...",
  "paso_previo_obligatorio": "Acta de conciliación (Ley 2220/2022)",
  "autoridades_competentes": [
    {
      "entidad": "Juzgado de Familia",
      "objetivo": "Cobrar deuda y embargar salario",
      "norma_citada": "Art. 422 CGP (Ley 1564 de 2012)"
    },
    {
      "entidad": "Fiscalía General de la Nación",
      "objetivo": "Denunciar inasistencia alimentaria",
      "norma_citada": "Art. 233 Código Penal"
    }
  ],
  "remision_humana": null
}`}
          </pre>
        </div>
      </div>
    </div>
  );

  // ==========================================================================
  // FOOTER INSTITUCIONAL OSCURO
  // ==========================================================================
  const renderFooter = () => (
    <footer style={{ borderTop: ui.border, backgroundColor: '#060607' }} className="py-10">
      <div className="max-w-[1280px] mx-auto px-4 sm:px-8 flex flex-wrap items-center justify-between gap-4 text-xs sm:text-sm" style={{ color: '#71717A' }}>
        <div className="flex items-center gap-3">
          <span className="w-5 h-5 rounded bg-white text-black font-black text-[10px] flex items-center justify-center">
            eA
          </span>
          <span className="text-[#D4D4D8] font-semibold">Esto es orientación ciudadana, no asesoría legal.</span>
        </div>
        <div className="flex flex-wrap items-center gap-5">
          <span>Fuentes: LegalApp (MinJusticia) + ChromaDB • 12 dic 2026</span>
          <span className="text-[#22C55E]">● No guardamos su audio</span>
        </div>
      </div>
    </footer>
  );

  return (
    <div
      style={{
        backgroundColor: ui.canvas,
        color: ui.text,
        fontSize: `${fontScalePx}px`,
        minHeight: '100vh',
      }}
      className="font-mastra-sans antialiased selection:bg-[#22C55E] selection:text-black flex flex-col justify-between"
    >
      <style>{`
        @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500;700&display=swap');
        .font-mastra-sans {
          font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
        }
        .mastra-focus:focus-visible {
          outline: 3px solid #22C55E !important;
          outline-offset: 3px !important;
        }
      `}</style>

      {renderMastraNavbar()}

      {/* Toast oscuro flotante sin alert() */}
      {toast && (
        <div
          role="status"
          aria-live="polite"
          style={{
            backgroundColor: '#16161A',
            border: '1px solid rgba(34,197,94,0.45)',
            boxShadow: '0 20px 40px rgba(0,0,0,0.8)',
          }}
          className="fixed bottom-6 right-6 z-50 max-w-md px-5 py-3.5 rounded-2xl text-sm font-semibold text-white flex items-center gap-3"
        >
          <Sparkles className="w-4 h-4 text-[#22C55E] shrink-0" />
          <span>{toast}</span>
        </div>
      )}

      <main className="flex-1">
        {viewMode === 'web' && (
          <>
            {webScreen === 'W1' && renderW1()}
            {webScreen === 'W2' && renderW2()}
            {webScreen === 'W3' && renderW3()}
            {webScreen === 'W4' && renderW4()}
            {webScreen === 'W5' && renderW5()}
            {webScreen === 'W6' && renderW6()}
            {webScreen === 'W7' && renderW7()}
            {webScreen === 'W8' && renderW8()}
          </>
        )}

        {viewMode === 'mobile' && renderMobileSimulator()}
        {viewMode === 'system' && renderDesignSystemTab()}
      </main>

      {renderFooter()}
    </div>
  );
}