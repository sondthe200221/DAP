export function sourceName(id: string) {
  const number = /^E([1-9]\d*)$/.exec(id)?.[1];
  return number ? `Nguồn ${number}` : 'Nguồn tham khảo';
}

export function readableCitations(text: string) {
  return text.replace(/\[(E[1-9]\d*)\]/g, (_, id: string) => `(${sourceName(id)})`);
}

export const reviewReasons: Record<string, string> = {
  uncited: 'Nhận định này chưa chỉ rõ văn bản làm căn cứ.',
  unknown_source: 'Chưa tìm thấy nguồn được dẫn trong lượt tra cứu này.',
  conditional_subject_unresolved: 'Chưa xác định được nhận định nói đúng bên và đúng điều kiện trong nguồn.',
  exception_not_preserved: 'Phần ngoại lệ trong câu trả lời chưa khớp với nguồn.',
  exception_omitted: 'Câu trả lời chưa nêu ngoại lệ cần đọc cùng quy định.',
  below_entailment_threshold: 'Mức độ hỗ trợ từ đoạn nguồn chưa đủ rõ.',
  claim_too_long: 'Nhận định quá dài để kiểm tra đầy đủ trong lượt này.',
  source_window_budget_exceeded: 'Chưa kiểm tra hết các đoạn nguồn liên quan.',
  pair_token_budget_exceeded: 'Chưa kiểm tra được đầy đủ nhận định cùng đoạn nguồn.',
};
