import type { AnswerResult } from '../types/chat';

interface MockAnswerEntry {
  keywords: string[];
  result: AnswerResult;
}

const pythonAnswers: MockAnswerEntry[] = [
  {
    keywords: ['exception', 'what is', 'define'],
    result: {
      answer:
        'An exception is an error that occurs during the execution of a program [1]. Even if a statement or expression is syntactically correct, it may cause an error when an attempt is made to execute it [2]. Exceptions come in different types, and the type is printed as part of the error message [3].',
      citations: [
        {
          number: 1,
          sourceTitle: 'Python Errors and Exceptions',
          sourceUrl: 'https://docs.python.org/3/tutorial/errors.html',
          headingPath: 'Errors and Exceptions > 8.2. Exceptions',
          excerpt:
            'Errors detected during execution are called exceptions.',
        },
        {
          number: 2,
          sourceTitle: 'Python Errors and Exceptions',
          sourceUrl: 'https://docs.python.org/3/tutorial/errors.html',
          headingPath: 'Errors and Exceptions > 8.2. Exceptions',
          excerpt:
            'Even if a statement or expression is syntactically correct, it may cause an error when an attempt is made to execute it.',
        },
        {
          number: 3,
          sourceTitle: 'Python Errors and Exceptions',
          sourceUrl: 'https://docs.python.org/3/tutorial/errors.html',
          headingPath: 'Errors and Exceptions > 8.2. Exceptions',
          excerpt:
            'Exceptions come in different types.',
        },
      ],
      confidence: 'high',
      hasRelevantInfo: true,
      insufficientEvidence: false,
      abstentionReason: null,
    },
  },
  {
    keywords: ['handle', 'handling', 'try', 'except', 'how'],
    result: {
      answer:
        'You can handle exceptions using a try statement [1]. The try clause is executed first, and if an exception occurs, the except clause is executed [2]. A try statement may have more than one except clause to handle different exception types, but at most one handler will be executed [3].',
      citations: [
        {
          number: 1,
          sourceTitle: 'Python Errors and Exceptions',
          sourceUrl: 'https://docs.python.org/3/tutorial/errors.html',
          headingPath: 'Errors and Exceptions > 8.3. Handling Exceptions',
          excerpt:
            'It is possible to write programs that handle selected exceptions. The try statement works as follows.',
        },
        {
          number: 2,
          sourceTitle: 'Python Errors and Exceptions',
          sourceUrl: 'https://docs.python.org/3/tutorial/errors.html',
          headingPath: 'Errors and Exceptions > 8.3. Handling Exceptions',
          excerpt:
            'First, the try clause is executed.',
        },
        {
          number: 3,
          sourceTitle: 'Python Errors and Exceptions',
          sourceUrl: 'https://docs.python.org/3/tutorial/errors.html',
          headingPath: 'Errors and Exceptions > 8.3. Handling Exceptions',
          excerpt:
            'A try statement may have more than one except clause, to specify handlers for different exceptions. At most one handler will be executed.',
        },
      ],
      confidence: 'high',
      hasRelevantInfo: true,
      insufficientEvidence: false,
      abstentionReason: null,
    },
  },
  {
    keywords: ['except', 'finally', 'difference', 'between'],
    result: {
      answer:
        'The except clause handles exceptions that occur in the try block [1], while the finally clause executes as the last task before the try statement completes, regardless of whether an exception occurred [2]. The finally clause is also executed when leaving the try statement via break, continue, or return [3].',
      citations: [
        {
          number: 1,
          sourceTitle: 'Python Errors and Exceptions',
          sourceUrl: 'https://docs.python.org/3/tutorial/errors.html',
          headingPath: 'Errors and Exceptions > 8.3. Handling Exceptions',
          excerpt:
            'It is possible to write programs that handle selected exceptions. The try statement works as follows.',
        },
        {
          number: 2,
          sourceTitle: 'Python Errors and Exceptions',
          sourceUrl: 'https://docs.python.org/3/tutorial/errors.html',
          headingPath: 'Errors and Exceptions > 8.3. Handling Exceptions > finally',
          excerpt:
            'If a finally clause is present, the finally clause will execute as the last task before the try statement completes.',
        },
        {
          number: 3,
          sourceTitle: 'Python Errors and Exceptions',
          sourceUrl: 'https://docs.python.org/3/tutorial/errors.html',
          headingPath: 'Errors and Exceptions > 8.3. Handling Exceptions > finally',
          excerpt:
            'The finally clause is also executed "on the way out" when any other clause of the try statement is left via a break, continue or return statement.',
        },
      ],
      confidence: 'high',
      hasRelevantInfo: true,
      insufficientEvidence: false,
      abstentionReason: null,
    },
  },
  {
    keywords: ['not handled', 'unhandled', 'what happens', 'no handler'],
    result: {
      answer:
        'If an exception is not handled by the program, it results in an error message and the program terminates [1]. Most exceptions are not handled by programs and result in error messages [2]. The traceback provides a detailed record of the call stack leading up to the unhandled exception [3].',
      citations: [
        {
          number: 1,
          sourceTitle: 'Python Errors and Exceptions',
          sourceUrl: 'https://docs.python.org/3/tutorial/errors.html',
          headingPath: 'Errors and Exceptions > 8.2. Exceptions',
          excerpt:
            'Most exceptions are not handled by programs, however, and result in error messages.',
        },
        {
          number: 2,
          sourceTitle: 'Python Errors and Exceptions',
          sourceUrl: 'https://docs.python.org/3/tutorial/errors.html',
          headingPath: 'Errors and Exceptions > 8.2. Exceptions',
          excerpt:
            'Errors detected during execution are called exceptions.',
        },
        {
          number: 3,
          sourceTitle: 'Python Errors and Exceptions',
          sourceUrl: 'https://docs.python.org/3/tutorial/errors.html',
          headingPath: 'Errors and Exceptions > Tracebacks',
          excerpt:
            'The traceback lists the lines of code that were executed leading up to the exception. It provides a detailed record of the call stack.',
        },
      ],
      confidence: 'high',
      hasRelevantInfo: true,
      insufficientEvidence: false,
      abstentionReason: null,
    },
  },
  {
    keywords: ['raise', 'throw', 'create exception'],
    result: {
      answer:
        'You can raise an exception using the raise statement [1]. The raise statement allows the programmer to force a specified exception to occur, for example: raise NameError("HiThere") [2]. Programs can also define their own exceptions by creating a new exception class derived from the Exception class [3].',
      citations: [
        {
          number: 1,
          sourceTitle: 'Python Errors and Exceptions',
          sourceUrl: 'https://docs.python.org/3/tutorial/errors.html',
          headingPath: 'Errors and Exceptions > 8.4. Raising Exceptions',
          excerpt:
            'The raise statement allows the programmer to force a specified exception to occur.',
        },
        {
          number: 2,
          sourceTitle: 'Python Errors and Exceptions',
          sourceUrl: 'https://docs.python.org/3/tutorial/errors.html',
          headingPath: 'Errors and Exceptions > 8.4. Raising Exceptions',
          excerpt:
            'The raise statement allows the programmer to force a specified exception to occur. For example: raise NameError("HiThere").',
        },
        {
          number: 3,
          sourceTitle: 'Python Errors and Exceptions',
          sourceUrl: 'https://docs.python.org/3/tutorial/errors.html',
          headingPath: 'Errors and Exceptions > 8.5. User-Defined Exceptions',
          excerpt:
            'Programs may name their own exceptions by creating a new exception class. Exceptions should typically be derived from the Exception class.',
        },
      ],
      confidence: 'high',
      hasRelevantInfo: true,
      insufficientEvidence: false,
      abstentionReason: null,
    },
  },
  {
    keywords: ['traceback', 'stack trace', 'error message'],
    result: {
      answer:
        'A traceback is a report that lists the lines of code that were executed leading up to an exception [1]. It provides a detailed record of the call stack, showing the sequence of function calls that led to the error [2]. Tracebacks are displayed when unhandled exceptions occur and help programmers identify where the error originated [3].',
      citations: [
        {
          number: 1,
          sourceTitle: 'Python Errors and Exceptions',
          sourceUrl: 'https://docs.python.org/3/tutorial/errors.html',
          headingPath: 'Errors and Exceptions > Tracebacks',
          excerpt:
            'The traceback lists the lines of code that were executed leading up to the exception.',
        },
        {
          number: 2,
          sourceTitle: 'Python Errors and Exceptions',
          sourceUrl: 'https://docs.python.org/3/tutorial/errors.html',
          headingPath: 'Errors and Exceptions > Tracebacks',
          excerpt:
            'It provides a detailed record of the call stack.',
        },
        {
          number: 3,
          sourceTitle: 'Python Errors and Exceptions',
          sourceUrl: 'https://docs.python.org/3/tutorial/errors.html',
          headingPath: 'Errors and Exceptions > 8.2. Exceptions',
          excerpt:
            'Most exceptions are not handled by programs, however, and result in error messages.',
        },
      ],
      confidence: 'high',
      hasRelevantInfo: true,
      insufficientEvidence: false,
      abstentionReason: null,
    },
  },
];

const ianaAnswers: MockAnswerEntry[] = [
  {
    keywords: ['reserved', 'domain', 'what'],
    result: {
      answer:
        'Reserved domains are special-use domain names maintained by IANA for specific purposes [1]. These include test domains like .test, example domains like example.com, and invalid TLDs like .invalid [2]. They are defined in RFC 2606 and RFC 6761 [3].',
      citations: [
        {
          number: 1,
          sourceTitle: 'IANA-managed Reserved Domains',
          sourceUrl: 'https://www.iana.org/domains/reserved',
          headingPath: 'Reserved Domains > Overview',
          excerpt:
            'The Internet Assigned Numbers Authority (IANA) maintains registries of reserved domain names for special purposes.',
        },
        {
          number: 2,
          sourceTitle: 'IANA-managed Reserved Domains',
          sourceUrl: 'https://www.iana.org/domains/reserved',
          headingPath: 'Reserved Domains > Test Domains',
          excerpt:
            'The top-level domains .test, .example, .invalid, and .localhost are reserved for use in documentation and testing.',
        },
        {
          number: 3,
          sourceTitle: 'IANA-managed Reserved Domains',
          sourceUrl: 'https://www.iana.org/domains/reserved',
          headingPath: 'Reserved Domains > RFC References',
          excerpt:
            'These reservations are defined in RFC 2606 and RFC 6761.',
        },
      ],
      confidence: 'high',
      hasRelevantInfo: true,
      insufficientEvidence: false,
      abstentionReason: null,
    },
  },
  {
    keywords: ['test', 'example', 'invalid'],
    result: {
      answer:
        'IANA reserves several domains for testing and documentation. The .test, .example, .invalid, and .localhost TLDs are reserved for documentation and testing [1]. The domains example.com, example.net, and example.org are reserved for illustrative examples [2]. The .invalid TLD is designed to clearly be invalid and never resolve [3].',
      citations: [
        {
          number: 1,
          sourceTitle: 'IANA-managed Reserved Domains',
          sourceUrl: 'https://www.iana.org/domains/reserved',
          headingPath: 'Reserved Domains > Test Domains',
          excerpt:
            'The top-level domains .test, .example, .invalid, and .localhost are reserved for use in documentation and testing.',
        },
        {
          number: 2,
          sourceTitle: 'IANA-managed Reserved Domains',
          sourceUrl: 'https://www.iana.org/domains/reserved',
          headingPath: 'Reserved Domains > Example Domains',
          excerpt:
            'The domains example.com, example.net, and example.org are reserved for use in illustrative examples in documents.',
        },
        {
          number: 3,
          sourceTitle: 'IANA-managed Reserved Domains',
          sourceUrl: 'https://www.iana.org/domains/reserved',
          headingPath: 'Reserved Domains > Invalid TLDs',
          excerpt:
            'The .invalid TLD is intended to be clearly invalid and is used in examples where a domain name that does not resolve is needed.',
        },
      ],
      confidence: 'high',
      hasRelevantInfo: true,
      insufficientEvidence: false,
      abstentionReason: null,
    },
  },
];

const sourceAnswers: Record<string, MockAnswerEntry[]> = {
  'src-001': pythonAnswers,
  'src-002': ianaAnswers,
};

export function findMockAnswer(
  sourceId: string,
  question: string
): AnswerResult {
  const entries = sourceAnswers[sourceId];
  if (!entries) {
    return {
      answer: '',
      citations: [],
      confidence: 'low',
      hasRelevantInfo: false,
      insufficientEvidence: true,
      abstentionReason: 'No sufficiently relevant passages found in selected sources.',
    };
  }

  const lowerQuestion = question.toLowerCase();

  for (const entry of entries) {
    const matchCount = entry.keywords.filter((kw) =>
      lowerQuestion.includes(kw)
    ).length;
    if (matchCount >= 2) {
      return entry.result;
    }
  }

  for (const entry of entries) {
    const matchCount = entry.keywords.filter((kw) =>
      lowerQuestion.includes(kw)
    ).length;
    if (matchCount >= 1) {
      return { ...entry.result, confidence: 'medium' };
    }
  }

  return {
    answer: '',
    citations: [],
    confidence: 'low',
    hasRelevantInfo: false,
      insufficientEvidence: true,
      abstentionReason: 'No sufficiently relevant passages found in selected sources.',
  };
}
