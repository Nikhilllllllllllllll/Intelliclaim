// Color-coded & Purpose-Built Role Configuration — distinct workflows, modules & routes per persona

export const ROLE_CONFIG = {
  officer: {
    id: 'officer',
    label: 'Claims Officer',
    shortLabel: 'Officer',
    dropdownLabel: 'Claims Officer login',
    navLabel: 'For Claims Officers',
    tagline: 'Adjudicate cashless bills accurately inside the IRDAI 60-minute SLA.',
    personaName: 'Meera Nair',
    personaTitle: 'Senior Claims Adjudicator (L2)',
    defaultRoute: '/queue',
    theme: {
      accent: '#4F50FF',
      accentHover: '#3C3DE6',
      promoSolid: '#4F50FF',
      promoText: '#FFFFFF',
      softCard: '#E9E8FD',
      navPill: '#D6D8FF',
      lightBand: '#F0F0FF',
      dot: '#4F50FF',
      border: '#C7C8FA',
      badgeBg: '#E9E8FD',
      badgeText: '#3A3BE0'
    },
    permissions: [
      { route: '/queue', label: 'Claims Queue', access: 'Urgent Discharges, Hospital Replies & SIU Clearances' },
      { route: '/workspace', label: 'Claim Review Screen', access: 'Line Adjustments, Multi-Policy Splits & Cashless Vouchers' }
    ]
  },
  siu: {
    id: 'siu',
    label: 'SIU Fraud Investigator',
    shortLabel: 'SIU Lead',
    dropdownLabel: 'Fraud Investigator login',
    navLabel: 'For Fraud Team',
    tagline: 'Uncover hidden pixel tampering, collusion rings, and cancelled practitioners.',
    personaName: 'Vikram Rathore',
    personaTitle: 'Lead Special Investigation Officer',
    defaultRoute: '/queue',
    theme: {
      accent: '#C98200',
      accentHover: '#A86B00',
      promoSolid: '#FFAE00',
      promoText: '#18181D',
      softCard: '#FFEFCC',
      navPill: '#FFE299',
      lightBand: '#FFF8E7',
      dot: '#FFAE00',
      border: '#F5D07A',
      badgeBg: '#FFEFCC',
      badgeText: '#925B00'
    },
    permissions: [
      { route: '/queue', label: 'Flagged Claims Queue', access: 'Escalated & Tampered Cases Only' },
      { route: '/forensic-lab', label: 'Bill Forensic Check', access: 'ELA, CLAHE Noise, EXIF/DQT, Fraud Report PDF & Verdict' },
      { route: '/siu-intel', label: 'Fraud Patterns', access: 'Cross-Claim Doctor & Facility Risk Clusters' }
    ]
  },
  hospital: {
    id: 'hospital',
    label: 'Hospital TPA Desk',
    shortLabel: 'Hospital',
    dropdownLabel: 'Hospital Desk login',
    navLabel: 'For Hospitals',
    tagline: 'Run pre-submission checks, resolve insurer queries, and download vouchers fast.',
    personaName: 'Priya Krishnan',
    personaTitle: 'Billing Desk Coordinator',
    defaultRoute: '/hospital',
    theme: {
      accent: '#FF6B3D',
      accentHover: '#E55427',
      promoSolid: '#FF6B3D',
      promoText: '#FFFFFF',
      softCard: '#FFDECC',
      navPill: '#FFD2BC',
      lightBand: '#FFF3EC',
      dot: '#FF6B3D',
      border: '#FFC0A3',
      badgeBg: '#FFDECC',
      badgeText: '#B83914'
    },
    permissions: [
      { route: '/hospital', label: 'Facility Cashless Desk', access: 'Pre-Flight Bill Submission, Query Resolution & Vouchers' }
    ]
  },
  admin: {
    id: 'admin',
    label: 'Operations Executive',
    shortLabel: 'Admin',
    dropdownLabel: 'Operations Admin login',
    navLabel: 'For Leadership',
    tagline: 'Govern whitelist accounts, NMC/ROHINI/CGHS registries, audit trails, and SLA metrics.',
    personaName: 'Arvind Deshmukh',
    personaTitle: 'VP Claims Operations & Compliance',
    defaultRoute: '/analytics',
    theme: {
      accent: '#05404A',
      accentHover: '#032D35',
      promoSolid: '#05404A',
      promoText: '#FFFFFF',
      softCard: '#E7F6F6',
      navPill: '#C4E9EC',
      lightBand: '#F0F9FA',
      dot: '#05404A',
      border: '#9ED6DB',
      badgeBg: '#E7F6F6',
      badgeText: '#05404A'
    },
    permissions: [
      { route: '/analytics', label: 'Claims & Savings Overview', access: 'Live Statutory Savings, SLA Adherence & CSV Export' },
      { route: '/admin', label: 'Users & Registries', access: 'User Access, Password Rotation, NMC/ROHINI/CGHS & Activity Log' },
      { route: '/queue', label: 'All Claims Oversight', access: 'Full Organization Audit Queue' }
    ]
  }
};

export const canRoleAccess = (roleId, route) => {
  if (!roleId) return false;
  if (['/onboarding', '/manual', '/about', '/compliance', '/login', '/'].includes(route)) return true;

  const accessMap = {
    officer: ['/queue', '/workspace', '/forensic-lab', '/archive'],
    siu: ['/queue', '/forensic-lab', '/siu-intel', '/archive'],
    hospital: ['/hospital', '/archive'],
    admin: ['/analytics', '/admin', '/queue', '/archive', '/workspace']
  };
  return (accessMap[roleId] || []).includes(route);
};
