import type { Source, SourceChunk } from '../types/source';

export const mockSources: Source[] = [
  {
    id: 'src-001',
    title: 'Python Errors and Exceptions',
    url: 'https://docs.python.org/3/tutorial/errors.html',
    domain: 'docs.python.org',
    status: 'Ready',
    addedDate: '2024-01-15',
    documentId: 'cf51df19-f1aa-4c40-ac03-b009d1959b12',
    chunkCount: 12,
    summary:
      'Comprehensive guide to Python error handling, covering exceptions, the try/except/finally pattern, raising exceptions, exception chaining, and traceback interpretation.',
  },
  {
    id: 'src-002',
    title: 'IANA-managed Reserved Domains',
    url: 'https://www.iana.org/domains/reserved',
    domain: 'www.iana.org',
    status: 'Ready',
    addedDate: '2024-01-20',
    documentId: '8f2b1d6e-1f4a-4c8b-9f4e-2a4a0f4b7d21',
    chunkCount: 6,
    summary:
      'Documentation of special-use domain names reserved by IANA, including test domains, example domains, and invalid TLDs that should never appear in production traffic.',
  },
  {
    id: 'src-003',
    title: 'Writing for the Web',
    url: 'https://www.lib.ncsu.edu/web-style-guide/writing-for-the-web/en-and-em-dashes',
    domain: 'www.lib.ncsu.edu',
    status: 'Processing',
    addedDate: '2024-02-01',
    documentId: null,
    chunkCount: 0,
    summary: '',
  },
];

export const mockChunks: Record<string, SourceChunk[]> = {
  'src-001': [
    {
      index: 0,
      headingPath: 'Errors and Exceptions > 8.1. Syntax Errors',
      excerpt:
        'Syntax errors, also known as parsing errors, are perhaps the most common kind of complaint you get while you are still learning Python.',
      tokenCount: 142,
    },
    {
      index: 1,
      headingPath: 'Errors and Exceptions > 8.2. Exceptions',
      excerpt:
        'Even if a statement or expression is syntactically correct, it may cause an error when an attempt is made to execute it. Errors detected during execution are called exceptions.',
      tokenCount: 198,
    },
    {
      index: 2,
      headingPath: 'Errors and Exceptions > 8.2. Exceptions',
      excerpt:
        'Most exceptions are not handled by programs, however, and result in error messages as shown here. Exceptions come in different types.',
      tokenCount: 156,
    },
    {
      index: 3,
      headingPath: 'Errors and Exceptions > 8.3. Handling Exceptions',
      excerpt:
        'It is possible to write programs that handle selected exceptions. The try statement works as follows: First, the try clause is executed.',
      tokenCount: 187,
    },
    {
      index: 4,
      headingPath: 'Errors and Exceptions > 8.3. Handling Exceptions',
      excerpt:
        'A try statement may have more than one except clause, to specify handlers for different exceptions. At most one handler will be executed.',
      tokenCount: 165,
    },
    {
      index: 5,
      headingPath: 'Errors and Exceptions > 8.3. Handling Exceptions > finally',
      excerpt:
        'If a finally clause is present, the finally clause will execute as the last task before the try statement completes.',
      tokenCount: 134,
    },
    {
      index: 6,
      headingPath: 'Errors and Exceptions > 8.3. Handling Exceptions > finally',
      excerpt:
        'The finally clause is also executed "on the way out" when any other clause of the try statement is left via a break, continue or return statement.',
      tokenCount: 178,
    },
    {
      index: 7,
      headingPath: 'Errors and Exceptions > 8.4. Raising Exceptions',
      excerpt:
        'The raise statement allows the programmer to force a specified exception to occur. For example: raise NameError("HiThere").',
      tokenCount: 121,
    },
    {
      index: 8,
      headingPath: 'Errors and Exceptions > 8.5. User-Defined Exceptions',
      excerpt:
        'Programs may name their own exceptions by creating a new exception class. Exceptions should typically be derived from the Exception class.',
      tokenCount: 145,
    },
    {
      index: 9,
      headingPath: 'Errors and Exceptions > 8.6. Defining Clean-up Actions',
      excerpt:
        'The try statement has another optional clause which is intended to define clean-up actions that must be executed under all circumstances.',
      tokenCount: 138,
    },
    {
      index: 10,
      headingPath: 'Errors and Exceptions > 8.7. Predefined Clean-up Actions',
      excerpt:
        'Some objects define standard clean-up actions to be undertaken when the object is no longer needed, regardless of whether the operation succeeded or not.',
      tokenCount: 152,
    },
    {
      index: 11,
      headingPath: 'Errors and Exceptions > Tracebacks',
      excerpt:
        'The traceback lists the lines of code that were executed leading up to the exception. It provides a detailed record of the call stack.',
      tokenCount: 129,
    },
  ],
  'src-002': [
    {
      index: 0,
      headingPath: 'Reserved Domains > Overview',
      excerpt:
        'The Internet Assigned Numbers Authority (IANA) maintains registries of reserved domain names for special purposes.',
      tokenCount: 98,
    },
    {
      index: 1,
      headingPath: 'Reserved Domains > Test Domains',
      excerpt:
        'The top-level domains .test, .example, .invalid, and .localhost are reserved for use in documentation and testing.',
      tokenCount: 112,
    },
    {
      index: 2,
      headingPath: 'Reserved Domains > Example Domains',
      excerpt:
        'The domains example.com, example.net, and example.org are reserved for use in illustrative examples in documents.',
      tokenCount: 105,
    },
    {
      index: 3,
      headingPath: 'Reserved Domains > Invalid TLDs',
      excerpt:
        'The .invalid TLD is intended to be clearly invalid and is used in examples where a domain name that does not resolve is needed.',
      tokenCount: 118,
    },
    {
      index: 4,
      headingPath: 'Reserved Domains > RFC References',
      excerpt:
        'These reservations are defined in RFC 2606 and RFC 6761, which specify domain names that should never be installed as top-level domains.',
      tokenCount: 131,
    },
    {
      index: 5,
      headingPath: 'Reserved Domains > Implementation Notes',
      excerpt:
        'Application software and network infrastructure should treat reserved domains as non-routable and should not attempt to resolve them.',
      tokenCount: 124,
    },
  ],
};
