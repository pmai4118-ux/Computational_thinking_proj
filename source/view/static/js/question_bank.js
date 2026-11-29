(() => {
  "use strict";

  document.addEventListener("DOMContentLoaded", () => {
    const searchInput = document.getElementById("qb-search-input");
    const chips = document.querySelectorAll(".qb-chip");
    const cards = document.querySelectorAll(".qb-card");
    const countDisplay = document.getElementById("qb-count-display");
    const modal = document.getElementById("qb-modal");
    const modalClose = document.getElementById("qb-modal-close");
    const modalContent = document.getElementById("qb-modal-details");

    let currentCategory = "all";
    let searchQuery = "";

    function filterCards() {
      let visibleCount = 0;
      cards.forEach((card) => {
        const cat = card.getAttribute("data-category");
        const text = card.textContent.toLowerCase();
        const matchesCategory = currentCategory === "all" || cat === currentCategory;
        const matchesSearch = !searchQuery || text.includes(searchQuery);

        if (matchesCategory && matchesSearch) {
          card.style.display = "flex";
          visibleCount++;
        } else {
          card.style.display = "none";
        }
      });

      if (countDisplay) {
        countDisplay.textContent = `Hiển thị ${visibleCount} câu hỏi`;
      }
    }

    // Category chip click
    chips.forEach((chip) => {
      chip.addEventListener("click", () => {
        chips.forEach((c) => c.classList.remove("is-active"));
        chip.classList.add("is-active");
        currentCategory = chip.getAttribute("data-category");
        filterCards();
      });
    });

    // Search input
    if (searchInput) {
      searchInput.addEventListener("input", (e) => {
        searchQuery = e.target.value.toLowerCase().trim();
        filterCards();
      });
    }

    // Practice button click
    document.querySelectorAll(".js-qb-practice").forEach((btn) => {
      btn.addEventListener("click", async (e) => {
        e.preventDefault();
        const questionId = btn.getAttribute("data-question-id");
        btn.disabled = true;
        btn.textContent = "Đang khởi tạo...";

        try {
          const res = await fetch(`/api/questions/${encodeURIComponent(questionId)}/practice`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
          });
          if (!res.ok) throw new Error("Không thể tạo phiên luyện tập");
          const data = await res.json();
          window.location.href = data.redirect_url;
        } catch (err) {
          alert("Lỗi: " + err.message);
          btn.disabled = false;
          btn.textContent = "Luyện tập ngay";
        }
      });
    });

    // View detail modal
    document.querySelectorAll(".js-qb-detail").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const questionId = btn.getAttribute("data-question-id");
        if (!modal || !modalContent) return;

        modalContent.innerHTML = `<p style="padding: 2rem; text-align: center;">Đang tải thông tin câu hỏi và tiêu chí rubric...</p>`;
        modal.classList.add("is-open");

        try {
          const res = await fetch(`/api/questions/${encodeURIComponent(questionId)}`);
          if (!res.ok) throw new Error("Không tìm thấy câu hỏi");
          const q = await res.json();

          let criteriaHtml = "";
          if (q.rubric && q.rubric.criteria) {
            criteriaHtml = `
              <div style="margin-top: 1rem;">
                <h4 style="font-size: 0.9375rem; font-weight: 700; margin-bottom: 0.5rem; color: #1e293b;">
                  📋 Bảng tiêu chí Rubric đánh giá (${q.rubric.criteria.length} tiêu chí · Tối đa ${q.rubric.maximum_score} điểm)
                </h4>
                <table class="qb-rubric-table">
                  <thead>
                    <tr>
                      <th style="width: 25%;">Tiêu chí</th>
                      <th style="width: 35%;">Bằng chứng kỳ vọng</th>
                      <th style="width: 40%;">Thang điểm (0, 1, 2)</th>
                    </tr>
                  </thead>
                  <tbody>
                    ${q.rubric.criteria
                      .map(
                        (c) => `
                      <tr>
                        <td>
                          <strong>${c.label}</strong>
                          <div style="font-size: 0.75rem; color: #64748b; margin-top: 0.25rem;">Loại: <code>${c.criterion_type}</code></div>
                        </td>
                        <td>
                          <ul style="margin: 0; padding-left: 1.25rem;">
                            ${c.expected_evidence.map((ev) => `<li>${ev}</li>`).join("")}
                          </ul>
                        </td>
                        <td>
                          ${c.levels
                            .map(
                              (lvl) => `
                            <div style="margin-bottom: 0.375rem;">
                              <span style="font-weight: 700; color: ${lvl.score === 2 ? "#16a34a" : lvl.score === 1 ? "#d97706" : "#dc2626"};">
                                [${lvl.score} điểm]
                              </span> ${lvl.description}
                            </div>
                          `
                            )
                            .join("")}
                        </td>
                      </tr>
                    `
                      )
                      .join("")}
                  </tbody>
                </table>
              </div>
            `;
          }

          let hintsHtml = "";
          if (q.hints && q.hints.length > 0) {
            hintsHtml = `
              <div class="qb-hints-section" style="margin-top: 1.5rem;">
                <div class="qb-hints-header">
                  <h4 style="font-size: 0.9375rem; font-weight: 700; color: #b45309; margin: 0;">
                    💡 Gợi ý tư duy từ AI (${q.hints.length} cấp độ gợi ý)
                  </h4>
                </div>
                ${q.hints
                  .map(
                    (h) => `
                  <div class="qb-hint-item">
                    <div class="qb-hint-item__title">${h.title} <span style="font-size: 0.72rem; font-weight: 500; color: #92400e;">(${h.model_id ? `AI: ${h.model_id}` : "Gợi ý chuẩn hóa"})</span></div>
                    <div class="qb-hint-item__content">${h.content}</div>
                  </div>
                `
                  )
                  .join("")}
              </div>
            `;
          }

          modalContent.innerHTML = `
            <div>
              <div style="display: flex; gap: 0.5rem; align-items: center; margin-bottom: 0.5rem;">
                <span class="qb-tag qb-tag--${q.category}">${q.category}</span>
                <span style="font-size: 0.75rem; color: #64748b;">ID: <code>${q.id}</code> (v${q.version})</span>
              </div>
              <h3 style="font-size: 1.25rem; font-weight: 700; color: #0f172a; margin: 0 0 1rem; line-height: 1.4;">
                ${q.prompt}
              </h3>
              ${
                q.code
                  ? `
                <div style="background: #0f172a; color: #e2e8f0; padding: 1rem; border-radius: 8px; font-family: monospace; font-size: 0.8125rem; overflow-x: auto; margin-bottom: 1rem;">
                  <pre style="margin: 0;"><code>${q.code}</code></pre>
                </div>
              `
                  : ""
              }
              ${
                q.constraints && q.constraints.length > 0
                  ? `
                <div style="background: #f8fafc; border-left: 3px solid #6366f1; padding: 0.75rem 1rem; margin-bottom: 1rem; font-size: 0.8125rem;">
                  <strong>Ràng buộc kỹ thuật:</strong>
                  <ul style="margin: 0.25rem 0 0; padding-left: 1.25rem;">
                    ${q.constraints.map((cs) => `<li>${cs}</li>`).join("")}
                  </ul>
                </div>
              `
                  : ""
              }
              ${criteriaHtml}
              ${hintsHtml}
            </div>
          `;

          // Wire modal practice button
          const modalPracticeBtn = document.getElementById("qb-modal-practice-btn");
          if (modalPracticeBtn) {
            modalPracticeBtn.onclick = async () => {
              modalPracticeBtn.disabled = true;
              modalPracticeBtn.textContent = "Đang khởi tạo...";
              try {
                const pRes = await fetch(`/api/questions/${encodeURIComponent(q.id)}/practice`, {
                  method: "POST",
                  headers: { "Content-Type": "application/json" },
                });
                const pData = await pRes.json();
                window.location.href = pData.redirect_url;
              } catch (err) {
                alert("Lỗi: " + err.message);
                modalPracticeBtn.disabled = false;
                modalPracticeBtn.textContent = "Luyện tập ngay câu này";
              }
            };
          }
        } catch (err) {
          modalContent.innerHTML = `<p style="padding: 2rem; color: #dc2626; text-align: center;">Lỗi tải dữ liệu: ${err.message}</p>`;
        }
      });
    });

    // Close modal
    if (modalClose) {
      modalClose.addEventListener("click", () => {
        modal.classList.remove("is-open");
      });
    }

    if (modal) {
      modal.addEventListener("click", (e) => {
        if (e.target === modal) {
          modal.classList.remove("is-open");
        }
      });
    }
  });
})();
